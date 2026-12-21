"""Create tables and load the starter data on first run.

    python -m scripts.seed            # load data/studio.json + class catalog only if the database is empty
    python -m scripts.seed --force    # replace studio facts, FAQs and classes with the JSON files again
    python -m scripts.seed --force path/to/studio.json

--force discards edits made with the owner screens (studio details, FAQs, classes).
Bookings and announcements are never touched.
"""

import argparse
from pathlib import Path

from app.config import get_settings
from app.db import init_db, session_factory
from app.facts.bootstrap import load_starter_data
from app.facts.seed import DEFAULT_PATH


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--force", action="store_true", help="reload the JSON files over the owner's edits")
    args = parser.parse_args()
    settings = get_settings()
    catalog = None if settings.shopify_store_url else Path(settings.class_catalog_file)
    init_db()
    with session_factory()() as db:
        result = load_starter_data(db, args.path, catalog, force=args.force)
    print(f"Seed: {result.detail}")


if __name__ == "__main__":
    main()
