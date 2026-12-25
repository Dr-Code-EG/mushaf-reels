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
    from ..core.quran_fetcher import clean_ayah_text
    rows = await _fetch_surah_text(surah_id)
    text = [{"number": a["number"],
             "text": clean_ayah_text(surah_id, a["number"], a["text"])}
            for a in rows]
    return {"surah": surah_id, "ayahs": text}


@router.get("/prepare")
async def prepare_ayahs(surah: int, start: int, end: int, reciter: str, translation: str = "") -> dict:
    """Download ayah audios and return durations for the dashboard table."""
    if not (1 <= surah <= 114):
        raise HTTPException(status_code=400, detail="Invalid surah id")
    if end < start:
        raise HTTPException(status_code=400, detail="end must be >= start")
    try:
        ayahs = await fetch_ayahs(surah, start, end, reciter, translation=translation)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 - upstream fetch failure
        raise HTTPException(status_code=502,
                            detail=f"تعذر جلب الآيات: {exc}")
    return {
        "surah": surah,
        "reciter": reciter,
        "ayahs": [
            {
                "number": a.number,
                "text": a.text,
                "duration": a.duration,
                "translation": a.translation,
                "audio_path": str(a.audio_path),
            }
            for a in ayahs
        ],
    }
