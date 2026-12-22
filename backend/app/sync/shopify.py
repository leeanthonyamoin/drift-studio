"""Load Classes from a products.json catalog into the classes table: either a
local file (Drift Studio's demo schedule, data/products.json) or, optionally,
a public Shopify store's /products.json.

Polite by design: one paginated read every few hours, a generic User-Agent,
and nothing but GET requests.
"""

import json
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import session_factory
from app.manage.coaches import ensure_profiles
from app.models import StudioClass, SyncRun, utcnow
from app.sync.parser import is_rental_product, parse_variant

log = logging.getLogger(__name__)
USER_AGENT = "drift-studio/0.1 (read-only)"


def fetch_products(base_url: str, client: httpx.Client | None = None, max_pages: int = 20) -> list[dict[str, Any]]:
    own = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    try:
        products: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            resp = client.get(f"{base_url.rstrip('/')}/products.json", params={"limit": 250, "page": page})
            resp.raise_for_status()
            batch = resp.json().get("products", [])
            if not batch:
                break
            products.extend(batch)
        return products
    finally:
        if own:
            client.close()


def _anchor_date(variant: dict[str, Any], product: dict[str, Any]) -> datetime:
    raw = variant.get("created_at") or product.get("created_at") or product.get("updated_at")
    return datetime.fromisoformat(raw) if raw else datetime.now()


def apply_products(db: Session, products: list[dict[str, Any]], base_url: str) -> SyncRun:
    run = SyncRun(started_at=utcnow())
    db.add(run)
    now = utcnow()
    seen: set[int] = set()
    existing = {c.shopify_variant_id: c for c in db.scalars(select(StudioClass))}

    for product in products:
        run.products += 1
        for variant in product.get("variants", []):
            run.variants += 1
            title = variant.get("title") or ""
            if is_rental_product(product.get("title", ""), title):
                run.skipped += 1
                continue
            parsed = parse_variant(product.get("title", ""), title, _anchor_date(variant, product).date())
            vid = int(variant["id"])
            seen.add(vid)
            row = existing.get(vid) or StudioClass(shopify_variant_id=vid, first_seen_at=now)
            row.shopify_product_id = int(product["id"])
            row.product_handle = product.get("handle", "")
            # No store (a local catalog file): there is no online register page.
            row.product_url = f"{base_url.rstrip('/')}/products/{product.get('handle', '')}" if base_url else ""
            row.coach_raw = product.get("title", "")
            row.title_raw = title
            row.coaches = parsed.coaches
            row.is_collab = parsed.is_collab
            row.style = parsed.style
            row.piece = parsed.piece
            row.starts_at = parsed.starts_at
            row.parse_ok = parsed.ok
            row.parse_error = parsed.error
            try:
                row.price_php = float(variant["price"]) if variant.get("price") is not None else None
            except (TypeError, ValueError):
                row.price_php = None
            if row.price_php is not None and row.price_php <= 0:
                row.parse_ok = False
                row.parse_error = "price is zero"
            if variant.get("capacity") is not None:  # only our own catalog file has it; a store never does
                row.capacity = int(variant["capacity"])
            row.last_seen_at = now
            row.removed_at = None
            if vid not in existing:
                db.add(row)
            if row.parse_ok:
                run.parsed += 1
                ensure_profiles(db, row.coaches)
            else:
                run.unparsed += 1

    for vid, row in existing.items():
        # Negative ids are classes the owner added (app/manage/classes.py); a catalog never removes them.
        if vid > 0 and vid not in seen and row.removed_at is None:
            row.removed_at = now

    run.ok = True
    run.finished_at = utcnow()
    db.commit()
    return run


def run_sync(db: Session) -> SyncRun:
    base_url = get_settings().shopify_store_url
    try:
        products = fetch_products(base_url)
    except Exception as exc:  # network or JSON problem: record it, keep old data
        log.warning("class sync failed: %s", exc)
        run = SyncRun(started_at=utcnow(), finished_at=utcnow(), ok=False, error=str(exc)[:1000])
        db.add(run)
        db.commit()
        return run
    return apply_products(db, products, base_url)


def load_catalog_file(db: Session, path: Path) -> SyncRun:
    """Load a saved products.json ({'products': [...]}) with no store, so no register links."""
    products = json.loads(path.read_text(encoding="utf-8"))["products"]
    return apply_products(db, products, "")


def last_successful_sync(db: Session) -> SyncRun | None:
    return db.scalars(select(SyncRun).where(SyncRun.ok.is_(True)).order_by(SyncRun.id.desc()).limit(1)).first()


FAILURE_BACKOFF = timedelta(hours=1)


def sync_is_due(db: Session, interval: timedelta, now: datetime | None = None) -> bool:
    """Due when the last success is older than `interval`, but never sooner than
    an hour after a failed attempt (e.g. the store answering 429)."""
    now = now or utcnow()
    last_attempt = db.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(1)).first()
    if last_attempt is None:
        return True
    if not last_attempt.ok and now - (last_attempt.finished_at or last_attempt.started_at) < FAILURE_BACKOFF:
        return False
    last_ok = last_successful_sync(db)
    return last_ok is None or last_ok.finished_at is None or now - last_ok.finished_at >= interval


class SyncScheduler:
    """Runs the class sync in a background thread every N hours."""

    def __init__(self, interval_hours: float):
        self.interval = timedelta(hours=interval_hours)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="class-sync", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                with session_factory()() as db:
                    if sync_is_due(db, self.interval):
                        run = run_sync(db)
                        log.info("class sync: ok=%s parsed=%s unparsed=%s", run.ok, run.parsed, run.unparsed)
            except Exception:
                log.exception("class sync loop error")
            self._stop.wait(timeout=600)
