"""读取 RSS / Atom 新闻源，只用 Python 自带的库。"""

from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

USER_AGENT = "ai-morning-radio/1.0 (+https://github.com/)"


@dataclass
class Item:
    source: str
    title: str
    summary: str
    link: str


def _text(el: ET.Element | None) -> str:
    if el is None:
        return ""
    return "".join(el.itertext()).strip()


def _clean(s: str, limit: int = 300) -> str:
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)          # 去掉 HTML 标签
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_feed(data: bytes, source: str, max_items: int) -> list[Item]:
    root = ET.fromstring(data)
    items: list[Item] = []
    # RSS 2.0: <item>；Atom: <entry>
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        fields = {_local(c.tag): c for c in el}
        title = _clean(_text(fields.get("title")), 200)
        summary_el = next((fields[k] for k in ("description", "summary", "content") if k in fields), None)
        summary = _clean(_text(summary_el))
        link_el = fields.get("link")
        link = ""
        if link_el is not None:
            link = link_el.get("href") or _text(link_el)
        if title:
            items.append(Item(source, title, summary, link.strip()))
        if len(items) >= max_items:
            break
    return items


def fetch_feed(url: str, source: str, max_items: int, timeout: int = 20) -> list[Item]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    return parse_feed(data, source, max_items)


def fetch_all(feeds: list[dict]) -> list[Item]:
    all_items: list[Item] = []
    for f in feeds:
        name, url = f.get("name", f["url"]), f["url"]
        try:
            got = fetch_feed(url, name, int(f.get("max_items", 6)))
            print(f"[news] {name}: {len(got)} 条")
            all_items.extend(got)
        except Exception as e:  # 一个源坏了不影响其它源
            print(f"[news] {name} 读取失败：{e}")
    return all_items
