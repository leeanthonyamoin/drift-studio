"""Run the app locally on SQLite with Drift Studio's facts (no Docker, no OpenAI needed to load the page).

    python -m scripts.dev_sqlite      # http://127.0.0.1:8000
"""

import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./local-dev.db")
os.environ["SYNC_ENABLED"] = "false"

import uvicorn  # noqa: E402

from app.db import init_db, session_factory  # noqa: E402
from app.facts.seed import load_studio_json, seed  # noqa: E402
from app.sync.shopify import load_catalog_file  # noqa: E402

CATALOG = Path(__file__).resolve().parents[1] / "data" / "products.json"


def main() -> None:
    init_db()
    with session_factory()() as db:
        counts = seed(db, load_studio_json())
        run = load_catalog_file(db, CATALOG)
        print(f"Seeded Drift Studio facts: {counts}; classes parsed={run.parsed} unparsed={run.unparsed}")
    uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
