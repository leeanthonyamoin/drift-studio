"""Sync Classes from a Shopify store (if SHOPIFY_STORE_URL is set) or a saved catalog file.

    python -m scripts.sync_classes                 # fetch /products.json now
    python -m scripts.sync_classes --from-file X   # load a saved products.json instead
"""

import argparse
import json
from pathlib import Path

from app.config import get_settings
from app.db import init_db, session_factory
from app.sync.shopify import apply_products, run_sync


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-file", type=Path, help="a saved products.json ({'products': [...]})")
    args = parser.parse_args()
    init_db()
    with session_factory()() as db:
        if args.from_file:
            products = json.loads(args.from_file.read_text(encoding="utf-8"))["products"]
            run = apply_products(db, products, get_settings().shopify_store_url)
        else:
            run = run_sync(db)
    print(
        f"ok={run.ok} products={run.products} variants={run.variants} parsed={run.parsed} "
        f"unparsed={run.unparsed} skipped={run.skipped} error={run.error}"
    )


if __name__ == "__main__":
    main()
