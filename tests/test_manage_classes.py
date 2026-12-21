from datetime import date, datetime

import pytest

from app.facts import queries
from app.manage import classes
from app.manage.errors import InvalidInput
from tests.conftest import NOW


def form(**kw):
    base = {"coaches": "BEA x KAI", "style": "OPEN STYLE (BEGINNER)", "piece": "", "class_date": "2026-12-24", "start_time": "6:30 PM", "price_php": "₱350"}
    base.update(kw)
    return classes.ClassInput(**base)


def test_added_class_shows_in_the_assistant_schedule(db):
    row = classes.create(db, form())
    assert row.shopify_variant_id < 0 and row.is_collab and row.coaches == ["BEA", "KAI"]
    assert row.starts_at == datetime(2026, 12, 24, 18, 30) and row.price_php == 350
    found = queries.search_classes(db, NOW, "2026-12-24", "2026-12-24")
    assert [c["style"] for c in found["classes"]] == ["OPEN STYLE (BEGINNER)"]


def test_owner_ids_never_clash(db):
    a, b = classes.create(db, form()), classes.create(db, form(coaches="TRISH"))
    assert a.shopify_variant_id != b.shopify_variant_id


def test_edit_and_remove(synced_db):
    row = classes.upcoming(synced_db, date(2026, 12, 21))[0]
    classes.update(synced_db, row.id, form(coaches="RENEE", price_php="400"))
    assert synced_db.get(type(row), row.id).coach_raw == "RENEE"
    classes.remove(synced_db, row.id)
    assert row.id not in {r.id for r in classes.upcoming(synced_db, date(2026, 12, 21))}
    with pytest.raises(InvalidInput):
        classes.update(synced_db, row.id, form())


@pytest.mark.parametrize("bad", [{"coaches": " "}, {"style": ""}, {"class_date": "Dec 24"}, {"start_time": "evening"}, {"price_php": "free"}, {"price_php": "0"}])
def test_invalid_class_is_refused(db, bad):
    with pytest.raises(InvalidInput):
        classes.create(db, form(**bad))
