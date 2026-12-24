"""Starter data loads on the first run only, so owner edits survive restarts."""

from pathlib import Path

from app import db as app_db
from app.facts.bootstrap import load_starter_data
from app.models import StudioClass, StudioFact

ROOT = Path(__file__).resolve().parents[1]
STUDIO, CATALOG = ROOT / "data" / "studio.json", ROOT / "data" / "products.json"


def test_first_run_loads_then_keeps_owner_edits(engine):
    db = app_db.session_factory()()
    first = load_starter_data(db, STUDIO, CATALOG)
    assert first.facts_loaded and first.classes_loaded

    db.get(StudioFact, "studio.tagline").value = "Edited by the owner"
    db.commit()
    again = load_starter_data(db, STUDIO, CATALOG)
    assert not again.facts_loaded and not again.classes_loaded
    assert db.get(StudioFact, "studio.tagline").value == "Edited by the owner"


def test_force_reloads_the_json(engine):
    db = app_db.session_factory()()
    load_starter_data(db, STUDIO, CATALOG)
    db.get(StudioFact, "studio.tagline").value = "Edited"
    db.commit()
    forced = load_starter_data(db, STUDIO, CATALOG, force=True)
    assert forced.facts_loaded
    assert db.get(StudioFact, "studio.tagline").value != "Edited"
    assert db.query(StudioClass).count() == 351


def test_owner_classes_survive_a_catalog_reload(engine):
    from app.manage import classes, coaches

    db = app_db.session_factory()()
    load_starter_data(db, STUDIO, CATALOG)
    added = classes.create(db, classes.ClassInput([coaches.all_(db)[0].id], "ZUMBA", None, "2026-12-30", "09:00", "200", "30"))
    load_starter_data(db, STUDIO, CATALOG, force=True)
    assert db.get(StudioClass, added.id).removed_at is None
