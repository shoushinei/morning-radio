"""AI早班车：取新闻 → 写稿 → 念成 mp3 → 更新网站和播客 RSS。

用法（在仓库根目录）：
  python -m radio.main --site-dir site --site-url https://你的用户名.github.io/仓库名
  python -m radio.main --text-file 我的稿子.txt ...   # 直接念自己的稿子
  python -m radio.main --dry-run                      # 只写稿，不生成音频
"""

from __future__ import annotations

import argparse
import os
import sys
import tomllib
from datetime import datetime

from . import news, site, tts, writer


def today_tokyo():
    return datetime.now(site.TOKYO)


def load_config(path: str) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def manual_script(args, d) -> str | None:
    """自己放的稿子：命令行指定的文件 > 环境变量 SCRIPT_TEXT > input/日期.txt"""
    if args.text_file:
        with open(args.text_file, encoding="utf-8") as f:
            return f.read()
    if os.environ.get("SCRIPT_TEXT", "").strip():
        return os.environ["SCRIPT_TEXT"]
    p = os.path.join("input", f"{d:%Y-%m-%d}.txt")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return f.read()
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.toml")
    ap.add_argument("--site-dir", default="site")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "http://localhost:8000"))
    ap.add_argument("--text-file")
    ap.add_argument("--dry-run", action="store_true", help="只写稿子，不生成音频")
    args = ap.parse_args()

    cfg = load_config(args.config)
    now = today_tokyo()
    d = now.date()

    text = manual_script(args, d)
    if text:
        title, body = writer.split_title(text, f"{d.month}月{d.day}日的早班车")
        body = writer.clean_for_speech(body)
        print(f"[main] 使用自己放的稿子，{len(body)} 字")
    else:
        items = news.fetch_all(cfg.get("feeds", []))
        title, body = writer.write_script(cfg, items, d)

    print(f"[main] 标题：{title}")
    if args.dry_run:
        print(body)
        return 0

    ep_dir = os.path.join(args.site_dir, "episodes")
    os.makedirs(ep_dir, exist_ok=True)
    ep_id = f"{now:%Y-%m-%d-%H%M}"  # 每次运行一个新编号，补跑也不会顶掉已有的节目
    audio_rel, text_rel = f"episodes/{ep_id}.mp3", f"episodes/{ep_id}.txt"
    audio_path = os.path.join(args.site_dir, audio_rel)

    v = cfg.get("voice", {})
    tts.synthesize(body, audio_path, v.get("name", "zh-CN-XiaoxiaoNeural"), v.get("rate", "+0%"), v.get("pitch", "+0Hz"))
    with open(os.path.join(args.site_dir, text_rel), "w", encoding="utf-8") as f:
        f.write(f"{title}\n\n{body}\n")

    ep = {
        "id": ep_id,
        "date": f"{d:%Y-%m-%d}",
        "title": f"{d.month}/{d.day} {title}",
        "summary": body[:120].replace("\n", " ") + "…",
        "audio": audio_rel,
        "text": text_rel,
        "bytes": os.path.getsize(audio_path),
        "seconds": tts.mp3_seconds(audio_path),
        "published": now.replace(microsecond=0).isoformat(),
    }
    eps = site.build(args.site_dir, args.site_url, cfg["show"], ep)
    print(f"[main] 完成：{audio_rel}（约 {ep['seconds'] // 60} 分 {ep['seconds'] % 60} 秒），网站共 {len(eps)} 期")

    # 给 GitHub Actions 的后续步骤用
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"audio={audio_path}\ntitle={ep['title']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
