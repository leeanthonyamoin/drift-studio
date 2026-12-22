from datetime import date, datetime

import pytest

from app.facts import queries
from app.manage import classes, coaches
from app.manage.errors import InvalidInput
from tests.conftest import NOW


def ids(db, *names):
    """Profile ids for these coaches, adding the ones that have none yet."""
    coaches.ensure_profiles(db, list(names))
    db.flush()
    by_name = {c.name: c.id for c in coaches.all_(db)}
    return [by_name[n] for n in names]


def form(db, **kw):
    base = {"coach_ids": ids(db, "BEA", "KAI"), "capacity": "20", "style": "OPEN STYLE (BEGINNER)", "piece": "", "class_date": "2026-12-24", "start_time": "6:30 PM", "price_php": "₱350"}
    base.update(kw)
    return classes.ClassInput(**base)


def test_added_class_shows_in_the_assistant_schedule(db):
    row = classes.create(db, form(db))
    assert row.shopify_variant_id < 0 and row.is_collab and row.coaches == ["BEA", "KAI"]
    assert row.starts_at == datetime(2026, 12, 24, 18, 30) and row.price_php == 350
    found = queries.search_classes(db, NOW, "2026-12-24", "2026-12-24")
    assert [c["style"] for c in found["classes"]] == ["OPEN STYLE (BEGINNER)"]


def test_owner_ids_never_clash(db):
    a, b = classes.create(db, form(db)), classes.create(db, form(db, coach_ids=ids(db, "TRISH")))
    assert a.shopify_variant_id != b.shopify_variant_id


def test_edit_and_remove(synced_db):
    row = classes.upcoming(synced_db, date(2026, 12, 21))[0]
    classes.update(synced_db, row.id, form(synced_db, coach_ids=ids(synced_db, "RENEE"), price_php="400"))
    assert synced_db.get(type(row), row.id).coach_raw == "RENEE"
    classes.remove(synced_db, row.id)
    assert row.id not in {r.id for r in classes.upcoming(synced_db, date(2026, 12, 21))}
    with pytest.raises(InvalidInput):
        classes.update(synced_db, row.id, form(synced_db))


@pytest.mark.parametrize("bad", [{"coach_ids": []}, {"coach_ids": [999]}, {"capacity": ""}, {"capacity": "0"}, {"capacity": "2.5"}, {"style": ""}, {"class_date": "Dec 24"}, {"start_time": "evening"}, {"price_php": "free"}, {"price_php": "0"}])
def test_invalid_class_is_refused(db, bad):
    with pytest.raises(InvalidInput):
        classes.create(db, form(db, **bad))
