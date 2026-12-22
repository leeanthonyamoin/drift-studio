"""Decide when the starter data in data/ is loaded into the database.

The owner edits studio details, classes and FAQs in the database (see
app/manage), so the JSON files are only a starting point: they are loaded on
the first run, and again only when forced.
"""

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.seed import load_studio_json, seed
from app.manage.coaches import ensure_profiles
from app.models import Coach, StudioClass, StudioFact
from app.sync.shopify import load_catalog_file


@dataclass
class BootstrapResult:
    facts_loaded: bool
    classes_loaded: bool
    detail: str


def has_facts(db: Session) -> bool:
    return db.scalars(select(StudioFact.key).limit(1)).first() is not None


def has_classes(db: Session) -> bool:
    return db.scalars(select(StudioClass.id).limit(1)).first() is not None


def load_starter_data(db: Session, studio_path: Path, catalog_path: Path | None, force: bool = False) -> BootstrapResult:
    """Load studio.json and the class catalog when the database has none of them yet (or when forced)."""
    notes = []
    facts_loaded = force or not has_facts(db)
    if facts_loaded:
        notes.append(f"facts {seed(db, load_studio_json(studio_path))} from {studio_path.name}")
    else:
        notes.append("facts kept (already in the database)")

    classes_loaded = bool(catalog_path and catalog_path.is_file() and (force or not has_classes(db)))
    if classes_loaded:
        run = load_catalog_file(db, catalog_path)
        notes.append(f"classes parsed={run.parsed} unparsed={run.unparsed} from {catalog_path.name}")
    else:
        notes.append("classes kept")
    if db.scalars(select(Coach.id).limit(1)).first() is None:  # a database from before coach profiles
        ensure_profiles(db, [n for names in db.scalars(select(StudioClass.coaches).where(StudioClass.parse_ok.is_(True))) for n in names])
        db.commit()
    return BootstrapResult(facts_loaded, classes_loaded, "; ".join(notes))
