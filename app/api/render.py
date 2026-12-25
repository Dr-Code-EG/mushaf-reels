"""Render endpoint with WebSocket progress broadcasting."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from ..core.config import AMBIENT_SOUNDS, PROJECTS_DIR, TRANSLATIONS, UPLOADS_DIR
from ..core.render import TEMPLATES, RenderRequest, render_video

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/render", tags=["render"])

FONTS = {"Amiri", "Amiri Quran", "Scheherazade New"}


class ImageRange(BaseModel):
    path: str
    ayah_start: int = Field(ge=1)
    ayah_end: int = Field(ge=1)
    effect: Literal["ken_burns_in", "ken_burns_out", "pan_right",
                    "pan_left", "static"] = "ken_burns_in"

    @field_validator("path")
    @classmethod
    def path_must_be_uploaded(cls, v: str) -> str:
        p = Path(v).resolve()
        roots = [UPLOADS_DIR.resolve(), PROJECTS_DIR.resolve()]
        if not any(p.is_relative_to(r) for r in roots) or not p.is_file():
            raise ValueError("image path must be an uploaded background")
        return str(p)


class RenderBody(BaseModel):
    project_id: int = 0
    surah: int = Field(ge=1, le=114)
    ayah_start: int = Field(ge=1)
    ayah_end: int = Field(ge=1)
    reciter_folder: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    aspect: Literal["9_16", "16_9", "1_1", "4_5"] = "9_16"
    image_ranges: list[ImageRange] = []
    template: str = "cream"
    font_name: Optional[str] = None
    font_size: int = Field(default=180, ge=24, le=220)
    font_color: Optional[str] = None
    outline_color: Optional[str] = None
    outline: float = Field(default=3.0, ge=0, le=10)
    shadow: float = Field(default=2.0, ge=0, le=10)
    margin_v: Optional[int] = Field(default=None, ge=0, le=1200)
    alignment: Optional[int] = Field(default=None, ge=1, le=9)
    crf: int = Field(default=22, ge=10, le=40)
    fps: Literal[24, 30, 60] = 30
    preset: Literal["ultrafast", "veryfast", "fast", "medium"] = "veryfast"
    fade_ms: int = Field(default=350, ge=0, le=3000)
    translation: str = ""
    watermark_text: str = Field(default="", max_length=80)
    watermark_position: Literal["top_right", "top_left", "top_center",
                                 "bottom_right", "bottom_left",
                                 "bottom_center"] = "top_right"
    watermark_size: int = Field(default=56, ge=16, le=120)
    watermark_opacity: float = Field(default=0.75, ge=0.05, le=1.0)
    show_surah_title: bool = False
    ambient_sound: str = "none"
    ambient_volume: float = Field(default=0.12, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def check_choices(self):
        if self.ayah_end < self.ayah_start:
            raise ValueError("ayah_end must be >= ayah_start")
        if self.template not in TEMPLATES:
            raise ValueError(f"unknown template {self.template!r}")
        if self.font_name is not None and self.font_name not in FONTS:
            raise ValueError(f"unknown font {self.font_name!r}")
        if self.translation and self.translation not in TRANSLATIONS:
            raise ValueError(f"unknown translation {self.translation!r}")
        if self.ambient_sound != "none" and self.ambient_sound not in AMBIENT_SOUNDS:
            raise ValueError(f"unknown ambient sound {self.ambient_sound!r}")
        return self


JOBS: dict[str, dict[str, Any]] = {}
LISTENERS: dict[str, list[asyncio.Queue]] = {}


def _emit(job_id: str, msg: dict) -> None:
    JOBS.setdefault(job_id, {})["last"] = msg
    for q in LISTENERS.get(job_id, []):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


async def _progress_cb(job_id: str, stage: str, pct: float, message: str) -> None:
    _emit(job_id, {"type": "progress", "stage": stage, "pct": pct,
                   "message": message})


def _set_project_status(project_id: int, status: str) -> None:
    if not project_id:
        return
    try:
        from ..core.db import Project, get_session
        with get_session() as s:
            p = s.get(Project, project_id)
            if p:
                p.status = status
                s.add(p)
                s.commit()
    except Exception:  # noqa: BLE001
        logger.exception("could not update project status")


@router.get("/templates")
async def list_templates() -> list[dict]:
    return [{"id": k} for k in TEMPLATES]


@router.post("")
async def start_render(body: RenderBody) -> dict:
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"status": "queued", "output": None, "last": None}

    async def runner() -> None:
        try:
            JOBS[job_id]["status"] = "running"
            _set_project_status(body.project_id, "rendering")
            _emit(job_id, {"type": "start", "job_id": job_id})
            req = RenderRequest(
                project_id=body.project_id or 0,
                surah=body.surah, ayah_start=body.ayah_start,
                ayah_end=body.ayah_end, reciter_folder=body.reciter_folder,
                aspect=body.aspect,
                image_ranges=[r.model_dump() for r in body.image_ranges],
                template=body.template, font_name=body.font_name,
                font_size=body.font_size, font_color=body.font_color,
                outline_color=body.outline_color, outline=body.outline,
                shadow=body.shadow, margin_v=body.margin_v,
                alignment=body.alignment, crf=body.crf, fps=body.fps,
                preset=body.preset, fade_ms=body.fade_ms,
                translation=body.translation,
                watermark_text=body.watermark_text,
                watermark_position=body.watermark_position,
                watermark_size=body.watermark_size,
                watermark_opacity=body.watermark_opacity,
                show_surah_title=body.show_surah_title,
                ambient_sound=body.ambient_sound,
                ambient_volume=body.ambient_volume,
            )
            output = await render_video(
                req, progress_cb=lambda s, p, m: _progress_cb(job_id, s, p, m))
            JOBS[job_id]["status"] = "done"
            JOBS[job_id]["output"] = str(output)
            _set_project_status(body.project_id, "done")
            _emit(job_id, {"type": "done", "pct": 1.0,
                           "message": "اكتمل التركيب",
                           "output_url": f"/api/render/file/{job_id}"})
        except Exception as exc:  # noqa: BLE001
            logger.exception("Render failed")
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["error"] = str(exc)
            _set_project_status(body.project_id, "error")
            _emit(job_id, {"type": "error", "message": str(exc)})

    asyncio.create_task(runner())
    return {"job_id": job_id}


@router.get("/status/{job_id}")
async def get_status(job_id: str) -> dict:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Unknown job")
    return job


@router.get("/file/{job_id}")
async def get_output_file(job_id: str):
    job = JOBS.get(job_id)
    if not job or not job.get("output"):
        raise HTTPException(status_code=404, detail="Output not ready")
    p = Path(job["output"])
    if not p.exists():
        raise HTTPException(status_code=404, detail="File missing")
    return FileResponse(str(p), media_type="video/mp4", filename=p.name)


@router.websocket("/ws/{job_id}")
async def ws_progress(websocket: WebSocket, job_id: str):
    await websocket.accept()
    q: asyncio.Queue = asyncio.Queue(maxsize=128)
    LISTENERS.setdefault(job_id, []).append(q)
    try:
        last = JOBS.get(job_id, {}).get("last")
        if last:
            await websocket.send_text(json.dumps(last, ensure_ascii=False))
        if last and last.get("type") in ("done", "error"):
            return
        while True:
            msg = await q.get()
            await websocket.send_text(json.dumps(msg, ensure_ascii=False))
            if msg.get("type") in ("done", "error"):
                break
    except WebSocketDisconnect:
        pass
    finally:
        try:
            LISTENERS.get(job_id, []).remove(q)
        except ValueError:
            pass
