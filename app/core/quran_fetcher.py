"""Fetch Quran text, optional translation, and per-ayah audio files."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import ssl
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

import httpx

from .config import (
    AMBIENT_CACHE_DIR,
    AMBIENT_SOUNDS,
    AUDIO_CACHE_DIR,
    EVERY_AYAH_BASE,
    QURAN_TEXT_API,
    QURAN_TRANSLATION_API,
    TEXT_CACHE_DIR,
    TRANSLATIONS,
    ensure_dirs,
)

logger = logging.getLogger(__name__)


def _client(timeout: float) -> httpx.AsyncClient:
    """HTTP client that honours an explicit proxy but not a malformed
    NO_PROXY (some environments ship '::1' unbracketed, which crashes
    httpx URL parsing before any request is made)."""
    proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
             or os.environ.get("ALL_PROXY") or os.environ.get("all_proxy"))
    # System CA store (not just certifi) so corporate/local proxies with
    # their own CA installed on the device keep working.
    return httpx.AsyncClient(timeout=timeout, trust_env=False,
                             proxy=proxy or None,
                             verify=ssl.create_default_context(),
                             headers={"User-Agent": "MushafReels/0.2 (https://github.com/Dr-Code-EG/mushaf-reels)"})
ProgressCb = Callable[[str, float, str], Awaitable[None]]
_RECITER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")


def _normalized_words(text: str) -> list[str]:
    plain = _DIACRITICS_RE.sub("", text).replace("ٱ", "ا").replace("إ", "ا")
    return plain.split()


@dataclass
class Ayah:
    number: int
    text: str
    audio_path: Path
    duration: float
    translation: str = ""


def clean_ayah_text(surah: int, number: int, text: str) -> str:
    """Strip BOM and the API's Basmala prefix where it is not part of the ayah."""
    text = text.replace("﻿", "").strip()
    if number == 1 and surah not in (1, 9):
        words = text.split()
        if _normalized_words(text)[:4] == ["بسم", "الله", "الرحمن", "الرحيم"]:
            text = " ".join(words[4:]).strip()
    return text


def validate_reciter_folder(reciter_folder: str) -> str:
    if not _RECITER_RE.match(reciter_folder or ""):
        raise ValueError(f"Invalid reciter folder: {reciter_folder!r}")
    return reciter_folder


async def _fetch_surah_edition(surah: int, edition: str) -> list[dict]:
    ensure_dirs()
    cache_file = TEXT_CACHE_DIR / f"{surah:03d}_{edition}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    if edition == "quran-uthmani":
        url = QURAN_TEXT_API.format(surah=surah)
    else:
        url = QURAN_TRANSLATION_API.format(surah=surah, edition=edition)
    async with _client(30.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()
    ayahs = [
        {"number": a["numberInSurah"], "text": a["text"]}
        for a in data["data"]["ayahs"]
    ]
    cache_file.write_text(json.dumps(ayahs, ensure_ascii=False), encoding="utf-8")
    return ayahs


async def _fetch_surah_text(surah: int) -> list[dict]:
    return await _fetch_surah_edition(surah, "quran-uthmani")


def _ffprobe_duration(path: Path) -> float:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            text=True,
        ).strip()
        return float(out)
    except Exception as exc:  # noqa: BLE001
        logger.warning("ffprobe failed for %s: %s", path, exc)
        return 0.0


def _looks_like_mp3(data: bytes) -> bool:
    return len(data) > 1000 and (
        data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)
    )


async def _download_ayah(client, reciter_folder, surah, ayah) -> Path:
    target_dir = AUDIO_CACHE_DIR / reciter_folder / f"{surah:03d}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{ayah:03d}.mp3"
    if target.exists() and target.stat().st_size > 0:
        return target
    url = EVERY_AYAH_BASE.format(reciter=reciter_folder, surah=surah, ayah=ayah)
    r = await client.get(url)
    r.raise_for_status()
    if not _looks_like_mp3(r.content):
        raise RuntimeError(f"Downloaded audio for ayah {ayah} is not a valid MP3")
    tmp = target.with_suffix(".mp3.part")
    tmp.write_bytes(r.content)
    tmp.replace(target)
    return target


async def fetch_ambient(sound_id: str) -> Optional[Path]:
    """Download (once) and return a cached ambient sound, or None on failure."""
    url = AMBIENT_SOUNDS.get(sound_id)
    if not url:
        return None
    ensure_dirs()
    target = AMBIENT_CACHE_DIR / f"{sound_id}.mp3"
    if target.exists() and target.stat().st_size > 0:
        return target
    try:
        async with _client(30.0) as client:
            r = await client.get(url)
            r.raise_for_status()
        if not _looks_like_mp3(r.content):
            raise RuntimeError("ambient download is not a valid MP3")
        tmp = target.with_suffix(".mp3.part")
        tmp.write_bytes(r.content)
        tmp.replace(target)
        return target
    except Exception as exc:  # noqa: BLE001 - ambient is optional
        logger.warning("Ambient sound %s unavailable: %s", sound_id, exc)
        return None


async def fetch_ayahs(surah, ayah_start, ayah_end, reciter_folder,
                      progress_cb=None, translation="") -> list[Ayah]:
    """Download text/audio (and optional translation) for an ayah range."""
    ensure_dirs()
    validate_reciter_folder(reciter_folder)
    if translation and translation not in TRANSLATIONS:
        raise ValueError(f"Unknown translation edition: {translation!r}")
    if ayah_end < ayah_start or ayah_start < 1:
        raise ValueError("Invalid ayah range")
    text = await _fetch_surah_text(surah)
    by_num = {a["number"]: clean_ayah_text(surah, a["number"], a["text"]) for a in text}
    if ayah_end > max(by_num):
        raise ValueError(f"Surah {surah} has {max(by_num)} ayahs, requested up to {ayah_end}")
    translation_by_num: dict[int, str] = {}
    if translation:
        rows = await _fetch_surah_edition(surah, translation)
        translation_by_num = {
            a["number"]: clean_ayah_text(surah, a["number"], a["text"]) for a in rows
        }
    results: list[Ayah] = []
    total = max(1, ayah_end - ayah_start + 1)
    async with _client(60.0) as client:
        sem = asyncio.Semaphore(4)

        async def worker(num: int) -> Ayah:
            async with sem:
                path = await _download_ayah(client, reciter_folder, surah, num)
            duration = await asyncio.to_thread(_ffprobe_duration, path)
            if duration <= 0:
                path.unlink(missing_ok=True)
                raise RuntimeError(f"Audio for ayah {num} has no duration")
            ayah = Ayah(number=num, text=by_num.get(num, ""), audio_path=path,
                        duration=duration,
                        translation=translation_by_num.get(num, ""))
            if progress_cb:
                await progress_cb("fetch", (len(results) + 1) / total,
                                  f"تم تنزيل آية {num}")
            return ayah

        tasks = [worker(n) for n in range(ayah_start, ayah_end + 1)]
        for fut in asyncio.as_completed(tasks):
            results.append(await fut)
    results.sort(key=lambda a: a.number)
    return results
