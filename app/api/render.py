"""Render endpoint with WebSocket progress broadcasting."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..core.config import PROJECTS_DIR
from ..core.render import RenderRequest, render_video

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/render", tags=["render"])


class RenderBody(BaseModel):
    project_id: int = 0
    surah: int
    ayah_start: int
    ayah_end: int
    reciter_folder: str
    aspect: str = "9_16"
    image_ranges: list[dict] = []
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


# In-memory job registry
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
    _emit(job_id, {"type": "progress", "stage": stage, "pct": pct, "message": message})


@router.post("")
async def start_render(body: RenderBody) -> dict:
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"status": "queued", "output": None, "last": None}

    async def runner() -> None:
        try:
            JOBS[job_id]["status"] = "running"
            _emit(job_id, {"type": "start", "job_id": job_id})
            req = RenderRequest(
                project_id=body.project_id or 0,
                surah=body.surah,
                ayah_start=body.ayah_start,
                ayah_end=body.ayah_end,
                reciter_folder=body.reciter_folder,
                aspect=body.aspect,
                image_ranges=body.image_ranges,
                font_name=body.font_name,
                font_size=body.font_size,
                font_color=body.font_color,
                outline_color=body.outline_color,
                outline=body.outline,
                shadow=body.shadow,
                margin_v=body.margin_v,
                alignment=body.alignment,
                crf=body.crf,
                fps=body.fps,
                preset=body.preset,
                fade_ms=body.fade_ms,
            )
            output = await render_video(
                req,
                progress_cb=lambda s, p, m: _progress_cb(job_id, s, p, m),
            )
            JOBS[job_id]["status"] = "done"
            JOBS[job_id]["output"] = str(output)
            _emit(
                job_id,
                {
                    "type": "done",
                    "pct": 1.0,
                    "message": "اكتمل التركيب",
                    "output_url": f"/api/render/file/{job_id}",
                },
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Render failed")
            JOBS[job_id]["status"] = "error"
            JOBS[job_id]["error"] = str(exc)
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
        # send last known event immediately if any
        last = JOBS.get(job_id, {}).get("last")
        if last:
            await websocket.send_text(json.dumps(last, ensure_ascii=False))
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
