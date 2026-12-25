"""Upload images for backgrounds."""
from __future__ import annotations

import io
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image

from ..core.config import UPLOADS_DIR, ensure_dirs

router = APIRouter(prefix="/api/media", tags=["media"])
ALLOWED = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
MAX_BYTES = 20 * 1024 * 1024


@router.post("/upload")
async def upload_image(file: UploadFile = File(...)) -> dict:
    ensure_dirs()
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(status_code=400,
                            detail=f"Unsupported file type: {ext}")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Image larger than 20MB")
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
            fmt = img.format
    except Exception:
        raise HTTPException(status_code=400, detail="File is not a valid image")
    if fmt != ALLOWED[ext]:
        raise HTTPException(status_code=400,
                            detail="Image content does not match its extension")
    new_name = f"{uuid.uuid4().hex}{ext}"
    target = UPLOADS_DIR / new_name
    target.write_bytes(data)
    return {"id": new_name, "path": str(target), "size": len(data)}


@router.get("/files/{name}")
async def get_file(name: str):
    # Only plain uploaded filenames, never a path.
    if Path(name).name != name or Path(name).suffix.lower() not in ALLOWED:
        raise HTTPException(status_code=404, detail="Not found")
    target = (UPLOADS_DIR / name).resolve()
    if not target.is_relative_to(UPLOADS_DIR.resolve()) or not target.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(str(target))
