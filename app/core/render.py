"""Orchestrate the full render pipeline."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

from .ass_builder import AssStyle, build_ass
from .config import FONTS_DIR, PROJECTS_DIR, UPLOADS_DIR, ensure_dirs
from .ffmpeg_runner import RenderOptions, build_command, concat_audio, run_ffmpeg
from .quran_fetcher import fetch_ayahs
from .timeline_builder import build_timeline

logger = logging.getLogger(__name__)

ProgressCb = Callable[[str, float, str], Awaitable[None]]

ASPECT_PRESETS = {
    "9_16": (1080, 1920),
    "16_9": (1920, 1080),
    "1_1": (1080, 1080),
    "4_5": (1080, 1350),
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
    font_name: str = "Amiri"
    font_size: int = 130
    font_color: str = "&H00FFFFFF"
    outline_color: str = "&H80000000"
    outline: float = 3.0
    shadow: float = 2.0
    margin_v: int = 280
    alignment: int = 2
    crf: int = 22
    fps: int = 30
    preset: str = "veryfast"
    fade_ms: int = 350


async def render_video(req: RenderRequest, progress_cb: Optional[ProgressCb] = None) -> Path:
    ensure_dirs()
    project_dir = PROJECTS_DIR / str(req.project_id)
    project_dir.mkdir(parents=True, exist_ok=True)

    if progress_cb:
        await progress_cb("fetch", 0.0, "بدء جلب الآيات...")

    ayahs = await fetch_ayahs(
        surah=req.surah,
        ayah_start=req.ayah_start,
        ayah_end=req.ayah_end,
        reciter_folder=req.reciter_folder,
        progress_cb=progress_cb,
    )
    if not ayahs:
        raise RuntimeError("لم يتم جلب أي آية.")

    if progress_cb:
        await progress_cb("audio", 0.0, "دمج الصوتيات...")
    combined_audio = project_dir / "audio.m4a"
    await concat_audio([a.audio_path for a in ayahs], combined_audio)

    if progress_cb:
        await progress_cb("timeline", 0.1, "بناء التتابع الزمني...")

    image_ranges = req.image_ranges or [
        {
            "path": str(_ensure_default_background(project_dir)),
            "ayah_start": ayahs[0].number,
            "ayah_end": ayahs[-1].number,
            "effect": "ken_burns_in",
        }
    ]

    timeline = build_timeline(ayahs, image_ranges)
    (project_dir / "timeline.json").write_text(
        json.dumps(timeline.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    width, height = ASPECT_PRESETS.get(req.aspect, (1080, 1920))
    style = AssStyle(
        font_name=req.font_name,
        font_size=req.font_size,
        primary_color=req.font_color,
        outline_color=req.outline_color,
        outline=req.outline,
        shadow=req.shadow,
        alignment=req.alignment,
        margin_v=req.margin_v,
    )

    if progress_cb:
        await progress_cb("subtitles", 0.15, "كتابة ملف الترجمة...")
    ass_path = project_dir / "subtitles.ass"
    build_ass(
        ass_path,
        width=width,
        height=height,
        ayahs=timeline.ayahs,
        style=style,
        fade_ms=req.fade_ms,
    )

    output_path = project_dir / f"output_{req.aspect}.mp4"
    image_paths = [Path(i.path) for i in timeline.images]
    image_durations = [max(0.5, i.end - i.start) for i in timeline.images]
    image_effects = [i.effect for i in timeline.images]

    opts = RenderOptions(
        width=width,
        height=height,
        fps=req.fps,
        crf=req.crf,
        preset=req.preset,
    )

    cmd = build_command(
        image_paths=image_paths,
        image_durations=image_durations,
        image_effects=image_effects,
        audio_path=combined_audio,
        ass_path=ass_path,
        fonts_dir=FONTS_DIR,
        output_path=output_path,
        opts=opts,
    )

    if progress_cb:
        await progress_cb("render", 0.2, "تشغيل FFmpeg...")

    rc = await run_ffmpeg(cmd, total_duration=timeline.duration_total, progress_cb=progress_cb)
    if rc != 0:
        raise RuntimeError(f"FFmpeg exited with code {rc}")

    if progress_cb:
        await progress_cb("done", 1.0, "اكتمل التركيب.")

    return output_path


def _ensure_default_background(project_dir: Path) -> Path:
    """Create a soft cream gradient background if none provided."""
    from PIL import Image, ImageDraw

    p = project_dir / "default_bg.jpg"
    if p.exists():
        return p
    w, h = 2160, 3840
    img = Image.new("RGB", (w, h), (251, 250, 246))
    draw = ImageDraw.Draw(img)
    # vertical gradient: cream → soft sage
    top = (251, 250, 246)
    bottom = (210, 230, 217)
    for y in range(h):
        ratio = y / h
        c = tuple(int(top[i] * (1 - ratio) + bottom[i] * ratio) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)
    img.save(p, "JPEG", quality=88)
    return p
