"""Orchestrate the full render pipeline."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

from .ass_builder import AssStyle, build_ass
from .config import FONTS_DIR, PROJECTS_DIR, SURAHS_JSON, ensure_dirs
from .ffmpeg_runner import RenderOptions, build_command, concat_audio, run_ffmpeg
from .quran_fetcher import fetch_ambient, fetch_ayahs
from .timeline_builder import build_timeline

logger = logging.getLogger(__name__)
ProgressCb = Callable[[str, float, str], Awaitable[None]]

ASPECT_PRESETS = {
    "9_16": (1080, 1920),
    "16_9": (1920, 1080),
    "1_1": (1080, 1080),
    "4_5": (1080, 1350),
}

# Visual templates (ported from the Daawa/studio-dawa variants): each sets
# the default background gradient and a readable text style for it. Any
# explicit style field in the request overrides the template.
# ASS colours are &HAABBGGRR.
TEMPLATES: dict[str, dict] = {
    "cream": {  # light cream -> sage, dark green text (readable!)
        "bg": ((251, 250, 246), (210, 230, 217)),
        "font_name": "Amiri", "font_color": "&H003D612F",
        "outline_color": "&H80FFFFFF", "alignment": 2, "margin_v": 420,
    },
    "night": {  # deep green, white text, gold-ish outline
        "bg": ((11, 31, 23), (18, 53, 36)),
        "font_name": "Amiri", "font_color": "&H00FFFFFF",
        "outline_color": "&H80003A24", "alignment": 5, "margin_v": 280,
    },
    "classic": {  # warm parchment, brown text, Scheherazade
        "bg": ((247, 238, 221), (232, 213, 174)),
        "font_name": "Scheherazade New", "font_color": "&H002A3A5C",
        "outline_color": "&H80FFFFFF", "alignment": 2, "margin_v": 420,
    },
    "nature": {  # soft green, white text with dark outline
        "bg": ((140, 190, 155), (70, 130, 90)),
        "font_name": "Amiri", "font_color": "&H00FFFFFF",
        "outline_color": "&H90002E1A", "alignment": 5, "margin_v": 280,
    },
    "cinematic": {  # dark slate, centred white text
        "bg": ((16, 20, 24), (42, 52, 64)),
        "font_name": "Amiri Quran", "font_color": "&H00FFFFFF",
        "outline_color": "&H90000000", "alignment": 5, "margin_v": 280,
    },
    "minimal": {  # plain white, near-black text
        "bg": ((255, 255, 255), (243, 244, 246)),
        "font_name": "Amiri", "font_color": "&H002A241F",
        "outline_color": "&H80FFFFFF", "alignment": 5, "margin_v": 280,
    },
}


@dataclass
class RenderRequest:
    project_id: int
    surah: int
    ayah_start: int
    ayah_end: int
    reciter_folder: str
    aspect: str
    image_ranges: list[dict]
    template: str = "cream"
    font_name: Optional[str] = None
    font_size: int = 180
    font_color: Optional[str] = None
    outline_color: Optional[str] = None
    outline: float = 3.0
    shadow: float = 2.0
    margin_v: Optional[int] = None
    alignment: Optional[int] = None
    crf: int = 22
    fps: int = 30
    preset: str = "veryfast"
    fade_ms: int = 350
    translation: str = ""
    watermark_text: str = ""
    watermark_position: str = "top_right"
    watermark_size: int = 56
    watermark_opacity: float = 0.75
    show_surah_title: bool = False
    ambient_sound: str = "none"
    ambient_volume: float = 0.12


def _surah_name(surah: int) -> str:
    try:
        for row in json.loads(SURAHS_JSON.read_text(encoding="utf-8")):
            if row["id"] == surah:
                return f"سورة {row['name_ar']}"
    except Exception:  # noqa: BLE001
        pass
    return ""


async def render_video(req: RenderRequest,
                       progress_cb: Optional[ProgressCb] = None) -> Path:
    ensure_dirs()
    project_dir = PROJECTS_DIR / str(req.project_id)
    project_dir.mkdir(parents=True, exist_ok=True)
    template = TEMPLATES.get(req.template, TEMPLATES["cream"])

    async def report(stage: str, pct: float, msg: str) -> None:
        if progress_cb:
            await progress_cb(stage, max(0.0, min(1.0, pct)), msg)

    await report("fetch", 0.02, "بدء جلب الآيات...")

    async def fetch_progress(stage, pct, msg):
        await report(stage, 0.02 + pct * 0.13, msg)

    ayahs = await fetch_ayahs(
        surah=req.surah, ayah_start=req.ayah_start, ayah_end=req.ayah_end,
        reciter_folder=req.reciter_folder, progress_cb=fetch_progress,
        translation=req.translation,
    )
    if not ayahs:
        raise RuntimeError("لم يتم جلب أي آية.")

    await report("audio", 0.16, "دمج الصوتيات...")
    combined_audio = project_dir / "audio.m4a"
    await concat_audio([a.audio_path for a in ayahs], combined_audio)

    ambient_path = None
    if req.ambient_sound and req.ambient_sound != "none":
        ambient_path = await fetch_ambient(req.ambient_sound)
        if ambient_path is None:
            await report("audio", 0.17, "صوت الطبيعة غير متاح، نكمل من غيره")

    await report("timeline", 0.18, "بناء التتابع الزمني...")
    image_ranges = req.image_ranges or [{
        "path": str(_ensure_default_background(project_dir, template, req.template)),
        "ayah_start": ayahs[0].number,
        "ayah_end": ayahs[-1].number,
        "effect": "ken_burns_in",
    }]
    timeline = build_timeline(ayahs, image_ranges)
    if not timeline.images:
        raise RuntimeError("نطاقات الصور غير صالحة.")
    (project_dir / "timeline.json").write_text(
        json.dumps(timeline.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8")

    width, height = ASPECT_PRESETS.get(req.aspect, (1080, 1920))
    style = AssStyle(
        font_name=req.font_name or template["font_name"],
        font_size=req.font_size,
        primary_color=req.font_color or template["font_color"],
        outline_color=req.outline_color or template["outline_color"],
        outline=req.outline,
        shadow=req.shadow,
        alignment=req.alignment if req.alignment is not None else template["alignment"],
        margin_v=req.margin_v if req.margin_v is not None else template["margin_v"],
    )

    await report("subtitles", 0.20, "كتابة ملف النص...")
    ass_path = project_dir / "subtitles.ass"
    build_ass(
        ass_path, width=width, height=height, ayahs=timeline.ayahs,
        style=style, fade_ms=req.fade_ms,
        watermark_text=req.watermark_text,
        watermark_position=req.watermark_position,
        watermark_size=req.watermark_size,
        watermark_opacity=req.watermark_opacity,
        surah_title=_surah_name(req.surah) if req.show_surah_title else "",
    )

    output_path = project_dir / f"output_{req.aspect}.mp4"
    opts = RenderOptions(width=width, height=height, fps=req.fps,
                         crf=req.crf, preset=req.preset)
    cmd = build_command(
        image_paths=[Path(i.path) for i in timeline.images],
        image_durations=[max(0.5, i.end - i.start) for i in timeline.images],
        image_effects=[i.effect for i in timeline.images],
        audio_path=combined_audio, ass_path=ass_path, fonts_dir=FONTS_DIR,
        output_path=output_path, opts=opts,
        ambient_path=ambient_path, ambient_volume=req.ambient_volume,
    )

    await report("render", 0.21, "تشغيل FFmpeg...")

    async def render_progress(stage, pct, msg):
        await report(stage, 0.21 + pct * 0.77, msg)

    rc = await run_ffmpeg(cmd, total_duration=timeline.duration_total,
                          progress_cb=render_progress)
    if rc != 0:
        raise RuntimeError(f"FFmpeg exited with code {rc}")
    await report("done", 1.0, "اكتمل التركيب.")
    return output_path


def _ensure_default_background(project_dir: Path, template: dict,
                               template_name: str) -> Path:
    """Create a soft gradient background for the template if none provided."""
    from PIL import Image, ImageDraw

    p = project_dir / f"default_bg_{template_name}.jpg"
    if p.exists():
        return p
    w, h = 2160, 3840
    top, bottom = template["bg"]
    img = Image.new("RGB", (w, h), top)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        ratio = y / h
        c = tuple(int(top[i] * (1 - ratio) + bottom[i] * ratio) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)
    img.save(p, "JPEG", quality=88)
    return p
