"""FastAPI entrypoint for MushafReels."""
from __future__ import annotations

import logging
import sys

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import media, projects, quran, render
from .core.config import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    WEB_DIR,
    ensure_dirs,
)
from .core.db import get_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    ensure_dirs()
    get_engine()
    app = FastAPI(title="MushafReels", version="0.1.0")

    app.include_router(quran.router)
    app.include_router(projects.router)
    app.include_router(media.router)
    app.include_router(render.router)

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"ok": True}

    if WEB_DIR.exists():
        app.mount(
            "/static",
            StaticFiles(directory=str(WEB_DIR), html=False),
            name="static",
        )

        @app.get("/")
        async def index():
            return FileResponse(str(WEB_DIR / "index.html"))

    return app


app = create_app()


def run() -> None:
    print(
        f"\n  🌿 MushafReels يعمل على: http://{DEFAULT_HOST}:{DEFAULT_PORT}\n",
        file=sys.stderr,
    )
    uvicorn.run(
        "app.main:app",
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    run()
