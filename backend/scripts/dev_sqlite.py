"""Run the API locally on SQLite with Drift Studio's facts (no Docker; chat needs the assistant on :8001).

    python -m scripts.dev_sqlite      # http://127.0.0.1:8000/api/docs

Starter data loads on the first run only; owner edits are kept between runs.
"""

import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./local-dev.db")
os.environ["SYNC_ENABLED"] = "false"

import uvicorn  # noqa: E402

from app.db import init_db, session_factory  # noqa: E402
from app.facts.bootstrap import load_starter_data  # noqa: E402
from app.facts.seed import DEFAULT_PATH  # noqa: E402

CATALOG = Path(__file__).resolve().parents[1] / "data" / "products.json"


def main() -> None:
    init_db()
    with session_factory()() as db:
        print(f"Seed: {load_starter_data(db, DEFAULT_PATH, CATALOG).detail}")
    uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
