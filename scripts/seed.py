"""Create tables, load data/studio.json and the class catalog.  Usage: python -m scripts.seed [path]"""

import sys
from pathlib import Path

from app.config import get_settings
from app.db import init_db, session_factory
from app.facts.seed import DEFAULT_PATH, load_studio_json, seed
from app.sync.shopify import load_catalog_file


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    init_db()
    with session_factory()() as db:
        counts = seed(db, load_studio_json(path))
        print(f"Seeded from {path}: {counts}")
        settings = get_settings()
        catalog = Path(settings.class_catalog_file)
        if not settings.shopify_store_url and catalog.is_file():
            run = load_catalog_file(db, catalog)
            print(f"Loaded classes from {catalog}: parsed={run.parsed} unparsed={run.unparsed}")


if __name__ == "__main__":
    main()
