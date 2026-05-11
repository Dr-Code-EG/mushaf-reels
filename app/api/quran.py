"""Quran data endpoints."""
from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from ..core.config import RECITERS_JSON, SURAHS_JSON
from ..core.quran_fetcher import fetch_ayahs

router = APIRouter(prefix="/api/quran", tags=["quran"])


@router.get("/surahs")
async def list_surahs() -> list[dict]:
    return json.loads(SURAHS_JSON.read_text(encoding="utf-8"))


@router.get("/reciters")
async def list_reciters() -> list[dict]:
    return json.loads(RECITERS_JSON.read_text(encoding="utf-8"))


@router.get("/surah/{surah_id}")
async def get_surah_text(surah_id: int) -> dict:
    from ..core.quran_fetcher import _fetch_surah_text

    if not (1 <= surah_id <= 114):
        raise HTTPException(status_code=400, detail="Invalid surah id")
    text = await _fetch_surah_text(surah_id)
    return {"surah": surah_id, "ayahs": text}


@router.get("/prepare")
async def prepare_ayahs(surah: int, start: int, end: int, reciter: str) -> dict:
    """Download ayah audios and return durations for the dashboard table."""
    if not (1 <= surah <= 114):
        raise HTTPException(status_code=400, detail="Invalid surah id")
    if end < start:
        raise HTTPException(status_code=400, detail="end must be >= start")
    ayahs = await fetch_ayahs(surah, start, end, reciter)
    return {
        "surah": surah,
        "reciter": reciter,
        "ayahs": [
            {
                "number": a.number,
                "text": a.text,
                "duration": a.duration,
                "audio_path": str(a.audio_path),
            }
            for a in ayahs
        ],
    }
