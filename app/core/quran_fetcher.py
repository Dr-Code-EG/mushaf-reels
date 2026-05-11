"""Fetch Quran text and per-ayah audio files."""
from __future__ import annotations

import asyncio
import json
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

import httpx

from .config import (
    AUDIO_CACHE_DIR,
    EVERY_AYAH_BASE,
    QURAN_TEXT_API,
    TEXT_CACHE_DIR,
    ensure_dirs,
)

logger = logging.getLogger(__name__)

ProgressCb = Callable[[str, float, str], Awaitable[None]]


@dataclass
class Ayah:
    number: int
    text: str
    audio_path: Path
    duration: float


async def _fetch_surah_text(surah: int) -> list[dict]:
    ensure_dirs()
    cache_file = TEXT_CACHE_DIR / f"{surah:03d}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    url = QURAN_TEXT_API.format(surah=surah)
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()

    ayahs = [
        {"number": a["numberInSurah"], "text": a["text"]}
        for a in data["data"]["ayahs"]
    ]
    cache_file.write_text(json.dumps(ayahs, ensure_ascii=False), encoding="utf-8")
    return ayahs


def _ffprobe_duration(path: Path) -> float:
    """Return audio duration in seconds using ffprobe."""
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(path),
            ],
            text=True,
        ).strip()
        return float(out)
    except Exception as exc:  # noqa: BLE001
        logger.warning("ffprobe failed for %s: %s", path, exc)
        return 0.0


async def _download_ayah(
    client: httpx.AsyncClient,
    reciter_folder: str,
    surah: int,
    ayah: int,
) -> Path:
    target_dir = AUDIO_CACHE_DIR / reciter_folder / f"{surah:03d}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{ayah:03d}.mp3"
    if target.exists() and target.stat().st_size > 0:
        return target

    url = EVERY_AYAH_BASE.format(reciter=reciter_folder, surah=surah, ayah=ayah)
    r = await client.get(url)
    r.raise_for_status()
    target.write_bytes(r.content)
    return target


async def fetch_ayahs(
    surah: int,
    ayah_start: int,
    ayah_end: int,
    reciter_folder: str,
    progress_cb: Optional[ProgressCb] = None,
) -> list[Ayah]:
    """Download text and audio for the requested ayah range, return list of Ayah."""
    ensure_dirs()
    text = await _fetch_surah_text(surah)
    by_num = {a["number"]: a["text"] for a in text}

    results: list[Ayah] = []
    total = max(1, ayah_end - ayah_start + 1)
    async with httpx.AsyncClient(timeout=60.0) as client:
        # download sequentially-ish but with light concurrency
        sem = asyncio.Semaphore(4)

        async def worker(num: int) -> Ayah:
            async with sem:
                path = await _download_ayah(client, reciter_folder, surah, num)
            duration = await asyncio.to_thread(_ffprobe_duration, path)
            ayah = Ayah(number=num, text=by_num.get(num, ""), audio_path=path, duration=duration)
            if progress_cb:
                done = len(results) + 1
                await progress_cb("fetch", done / total, f"تم تنزيل آية {num}")
            return ayah

        tasks = [worker(n) for n in range(ayah_start, ayah_end + 1)]
        for fut in asyncio.as_completed(tasks):
            results.append(await fut)

    results.sort(key=lambda a: a.number)
    return results
