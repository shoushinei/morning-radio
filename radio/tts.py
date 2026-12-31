"""用 edge-tts 把稿子转成 mp3。"""

from __future__ import annotations

import asyncio
import os
import time

import edge_tts


async def _speak(text: str, voice: str, rate: str, pitch: str, out_path: str) -> None:
    proxy = os.environ.get("EDGE_TTS_PROXY") or None
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, proxy=proxy)
    await comm.save(out_path)


def synthesize(text: str, out_path: str, voice: str, rate: str = "+0%", pitch: str = "+0Hz", tries: int = 3) -> None:
    last = None
    for i in range(1, tries + 1):
        try:
            asyncio.run(_speak(text, voice, rate, pitch, out_path))
            if os.path.getsize(out_path) > 1000:
                return
            raise RuntimeError("生成的文件是空的")
        except Exception as e:
            last = e
            print(f"[tts] 第 {i} 次失败：{e}")
            time.sleep(10 * i)
    raise RuntimeError(f"edge-tts 连续 {tries} 次失败：{last}")


def mp3_seconds(path: str) -> int:
    """edge-tts 默认输出 48kbps 的 mp3，用文件大小估算时长（不需要 ffmpeg）。"""
    return max(1, round(os.path.getsize(path) * 8 / 48000))
