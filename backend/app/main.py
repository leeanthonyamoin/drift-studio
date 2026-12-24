import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app import alerts, auth
from app.api import router as api_router
from app.config import get_settings
from app.db import init_db, session_factory
from app.guard import Guard
from app.manage.errors import InvalidInput
from app.sync.shopify import SyncScheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs full addresses, and a webhook's address is a secret


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_db()
    with session_factory()() as db:
        if auth.create_first_account(db, settings):
            logging.getLogger(__name__).info("Owner account created from ADMIN_USERNAME and ADMIN_PASSWORD.")
    scheduler = None
    if settings.sync_enabled and settings.shopify_store_url:
        scheduler = SyncScheduler(settings.sync_interval_hours)
        scheduler.start()
    yield
    if scheduler:
        scheduler.stop()


def create_app(*, run_lifespan: bool = True) -> FastAPI:
    production = get_settings().cookie_secure
    app = FastAPI(
        title="Drift Studio API",
        version="1.0.0",
        lifespan=lifespan if run_lifespan else None,
        openapi_url=None if production else "/api/v1/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
    )
    origins = get_settings().widget_origins
    if origins:
        # Lets the listed sites load public data and call /api/v1/chat from the widget.
        # No cookies are allowed cross-site, so owner routes stay same-site only.
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    app.add_middleware(Guard)

    @app.exception_handler(InvalidInput)
    def invalid_input(request: Request, exc: InvalidInput) -> JSONResponse:
        # Messages from app/manage are written for the owner to read.
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(DataError)
    def unstorable(request: Request, exc: DataError) -> JSONResponse:
        # Values Postgres can't hold, such as an id beyond its integers or a NUL character.
        return JSONResponse({"detail": "Something in that request isn't valid."}, status_code=422)

    @app.exception_handler(Exception)
    def crashed(request: Request, exc: Exception) -> JSONResponse:
        route = getattr(request.scope.get("route"), "path", "unknown route")
        alerts.send("error", f"Server error: {type(exc).__name__} in {request.method} {route}. The server log has the details.")
        return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500)

    app.include_router(api_router)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
