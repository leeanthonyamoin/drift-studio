import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.admin.routes import router as admin_router
from app.channels.web import router as web_router
from app.config import get_settings
from app.db import init_db
from app.sync.shopify import SyncScheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_db()
    scheduler = None
    if settings.sync_enabled and settings.shopify_store_url:
        scheduler = SyncScheduler(settings.sync_interval_hours)
        scheduler.start()
    yield
    if scheduler:
        scheduler.stop()


def create_app(*, run_lifespan: bool = True) -> FastAPI:
    app = FastAPI(title="Drift Studio Assistant", lifespan=lifespan if run_lifespan else None, docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.include_router(web_router)
    app.include_router(admin_router)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
