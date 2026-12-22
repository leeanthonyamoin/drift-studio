import logging

from fastapi import FastAPI

from app.turns import router as turns_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    # No public docs: only the backend talks to this service.
    app = FastAPI(title="Drift Studio Assistant", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(turns_router)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
