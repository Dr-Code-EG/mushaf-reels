"""Project CRUD."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from ..core.db import Project, get_session

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str
    surah: int = 1
    ayah_start: int = 1
    ayah_end: int = 1
    reciter: str = "alafasy"
    settings: dict = {}


class ProjectUpdate(BaseModel):
    name: str | None = None
    surah: int | None = None
    ayah_start: int | None = None
    ayah_end: int | None = None
    reciter: str | None = None
    settings: dict | None = None
    status: str | None = None


def _to_dict(p: Project) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "surah": p.surah,
        "ayah_start": p.ayah_start,
        "ayah_end": p.ayah_end,
        "reciter": p.reciter,
        "status": p.status,
        "settings": json.loads(p.settings_json or "{}"),
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


@router.get("")
async def list_projects() -> list[dict]:
    with get_session() as s:
        rows = s.exec(select(Project).order_by(Project.updated_at.desc())).all()
        return [_to_dict(p) for p in rows]


@router.post("")
async def create_project(body: ProjectCreate) -> dict:
    with get_session() as s:
        p = Project(
            name=body.name,
            surah=body.surah,
            ayah_start=body.ayah_start,
            ayah_end=body.ayah_end,
            reciter=body.reciter,
            settings_json=json.dumps(body.settings, ensure_ascii=False),
        )
        s.add(p)
        s.commit()
        s.refresh(p)
        return _to_dict(p)


@router.get("/{pid}")
async def get_project(pid: int) -> dict:
    with get_session() as s:
        p = s.get(Project, pid)
        if not p:
            raise HTTPException(status_code=404, detail="Project not found")
        return _to_dict(p)


@router.put("/{pid}")
async def update_project(pid: int, body: ProjectUpdate) -> dict:
    with get_session() as s:
        p = s.get(Project, pid)
        if not p:
            raise HTTPException(status_code=404, detail="Project not found")
        data = body.model_dump(exclude_unset=True)
        if "settings" in data:
            p.settings_json = json.dumps(data.pop("settings"), ensure_ascii=False)
        for k, v in data.items():
            setattr(p, k, v)
        p.updated_at = datetime.now(timezone.utc)
        s.add(p)
        s.commit()
        s.refresh(p)
        return _to_dict(p)


@router.delete("/{pid}")
async def delete_project(pid: int) -> dict:
    with get_session() as s:
        p = s.get(Project, pid)
        if not p:
            raise HTTPException(status_code=404, detail="Project not found")
        s.delete(p)
        s.commit()
        return {"deleted": pid}
