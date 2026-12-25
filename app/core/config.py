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
QURAN_TRANSLATION_API: str = "https://api.alquran.cloud/v1/surah/{surah}/{edition}"
EVERY_AYAH_BASE: str = "https://everyayah.com/data/{reciter}/{surah:03d}{ayah:03d}.mp3"

# Translation editions available from alquran.cloud (id -> Arabic label).
TRANSLATIONS: dict[str, str] = {
    "en.sahih": "الإنجليزية (Sahih International)",
    "fr.hamidullah": "الفرنسية (Hamidullah)",
    "ur.jalandhry": "الأوردو (Jalandhari)",
    "es.garcia": "الإسبانية (Garcia)",
    "de.bubenheim": "الألمانية (Bubenheim)",
}

# Optional ambient background sounds, downloaded once and cached locally.
# Public-domain / CC0 recordings from Wikimedia Commons (the old
# soundjay.com URLs used by the Daawa variant now return 404).
AMBIENT_SOUNDS: dict[str, str] = {
    "rain": "https://upload.wikimedia.org/wikipedia/commons/transcoded/0/0e/Rain_%281%29.ogg/Rain_%281%29.ogg.mp3",
    "wind": "https://upload.wikimedia.org/wikipedia/commons/transcoded/2/2d/Howling_wind.ogg/Howling_wind.ogg.mp3",
    "birds": "https://upload.wikimedia.org/wikipedia/commons/transcoded/8/80/Birds_singing_in_garden.ogg/Birds_singing_in_garden.ogg.mp3",
    "ocean": "https://upload.wikimedia.org/wikipedia/commons/transcoded/1/1f/Waves.ogg/Waves.ogg.mp3",
}
AMBIENT_CACHE_DIR: Path = CACHE_DIR / "ambient"


def ensure_dirs() -> None:
    for d in (
        DATA_ROOT,
        CACHE_DIR,
        AUDIO_CACHE_DIR,
        TEXT_CACHE_DIR,
        PROJECTS_DIR,
        UPLOADS_DIR,
        AMBIENT_CACHE_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)
