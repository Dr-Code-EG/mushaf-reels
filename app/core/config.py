"""Application configuration."""
from __future__ import annotations

import os
from pathlib import Path


def _data_root() -> Path:
    custom = os.environ.get("MUSHAF_REELS_HOME")
    if custom:
        return Path(custom).expanduser().resolve()
    home = Path.home()
    return home / "mushaf-reels"


DATA_ROOT: Path = _data_root()
CACHE_DIR: Path = DATA_ROOT / "cache"
AUDIO_CACHE_DIR: Path = CACHE_DIR / "audio"
TEXT_CACHE_DIR: Path = CACHE_DIR / "text"
PROJECTS_DIR: Path = DATA_ROOT / "projects"
UPLOADS_DIR: Path = DATA_ROOT / "uploads"
DB_PATH: Path = DATA_ROOT / "data.db"

APP_DIR: Path = Path(__file__).resolve().parent.parent
WEB_DIR: Path = APP_DIR / "web"
ASSETS_DIR: Path = APP_DIR / "data"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
SURAHS_JSON: Path = ASSETS_DIR / "surahs.json"
RECITERS_JSON: Path = ASSETS_DIR / "reciters.json"

DEFAULT_HOST: str = os.environ.get("MUSHAF_REELS_HOST", "127.0.0.1")
DEFAULT_PORT: int = int(os.environ.get("MUSHAF_REELS_PORT", "8765"))

QURAN_TEXT_API: str = "https://api.alquran.cloud/v1/surah/{surah}/quran-uthmani"
EVERY_AYAH_BASE: str = "https://everyayah.com/data/{reciter}/{surah:03d}{ayah:03d}.mp3"


def ensure_dirs() -> None:
    for d in (
        DATA_ROOT,
        CACHE_DIR,
        AUDIO_CACHE_DIR,
        TEXT_CACHE_DIR,
        PROJECTS_DIR,
        UPLOADS_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)
