"""Upload images for backgrounds."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..core.config import UPLOADS_DIR, ensure_dirs

router = APIRouter(prefix="/api/media", tags=["media"])

ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/upload")
async def upload_image(file: UploadFile = File(...)) -> dict:
    ensure_dirs()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")
    new_name = f"{uuid.uuid4().hex}{ext}"
    target = UPLOADS_DIR / new_name
    data = await file.read()
    target.write_bytes(data)
    return {"id": new_name, "path": str(target), "size": len(data)}


@router.get("/files/{name}")
async def get_file(name: str):
    from fastapi.responses import FileResponse

    target = UPLOADS_DIR / name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(str(target))
