from datetime import date, datetime

import pytest

from app.sync.parser import infer_year, is_rental_product, parse_variant, split_coaches

ANCHOR = date(2026, 12, 20)


def test_plain_class():
    p = parse_variant("BEA", "KPOP DANCE COVER (BEGINNER) CLASS | DEC 27 SUN (1:30PM)", ANCHOR)
    assert p.ok
    assert p.coaches == ["BEA"]
    assert p.style == "KPOP DANCE COVER (BEGINNER)"
    assert p.piece is None
    assert p.starts_at == datetime(2026, 12, 27, 13, 30)
    assert not p.is_collab


def test_collab_with_piece():
    p = parse_variant("NIKKO x SOLEIL", "DANCE WORKSHOP (COLLAB CLASS) 'AFTERGLOW CITY' | DEC 11 FRI (7:00PM)", date(2026, 12, 6))
    assert p.ok
    assert p.coaches == ["NIKKO", "SOLEIL"]
    assert p.is_collab
    assert p.style == "DANCE WORKSHOP"
    assert p.piece == "AFTERGLOW CITY"
    assert p.starts_at == datetime(2026, 12, 11, 19, 0)


@pytest.mark.parametrize(
    "title, expected",
    [
        ("OPEN STYLE | DEC 17 THURS (8:45PM)", datetime(2026, 12, 17, 20, 45)),
        ("HIP HOP COLLAB CLASS 'SIGNAL FLARE' | DEC 6  SUN (1:30 PM)", datetime(2026, 12, 6, 13, 30)),
        ("CHOREO COLLAB CLASS 'SLOW TIDE'| NOV 15 SUN (7:00PM)", datetime(2026, 11, 15, 19, 0)),
        ("HOUSE (COLLAB CLASS) 'RIZAL NIGHTS' | NOV 13 FRI1 (7:00PM)", datetime(2026, 11, 13, 19, 0)),
        ("FEMME | DEC 26 SAT (12:00PM)", datetime(2026, 12, 26, 12, 0)),
    ],
)
def test_format_variations(title, expected):
    p = parse_variant("COACH", title, ANCHOR)
    assert p.ok, p.error
    assert p.starts_at == expected


def test_weekday_mismatch_is_rejected_not_guessed():
    # Dec 27, 2026 is a Sunday; the store listed it as SAT.
    p = parse_variant("KAI", "OPEN STYLE | DEC 27 SAT (3:15PM)", ANCHOR)
    assert not p.ok
    assert "weekday" in p.error


@pytest.mark.parametrize(
    "title",
    [
        "Default Title",
        "INSTALLMENT (2ND PAYMENT)",
        "OPEN CHOREOGRAPHY | MAY 22 FRI 8:45PM",  # no parentheses around the time
        "COLLAB CHOREO CLASS 'NEON STEPS' | JULY 26 (3:15PM)",  # no weekday
    ],
)
def test_unparseable_titles(title):
    assert not parse_variant("COACH", title, ANCHOR).ok


def test_year_rolls_over_new_year():
    # A January class listed in late December belongs to next year.
    assert infer_year(1, 3, date(2027, 1, 3).weekday(), date(2026, 12, 28)) == 2027


def test_rental_products_are_skipped():
    assert is_rental_product("Dance Hall Rental", "1.5 hr")
    assert is_rental_product("Something", "3 hr")
    assert not is_rental_product("RENEE", "FEMME | DEC 21 MON (7:00PM)")


def test_split_coaches():
    assert split_coaches("BEA X KAI") == ["BEA", "KAI"]
    assert split_coaches("ZANDRO") == ["ZANDRO"]


def test_snapshot_parses_fully(products):
    from app.sync.shopify import _anchor_date

    ok = bad = 0
    for p in products:
        for v in p["variants"]:
            if is_rental_product(p["title"], v["title"]):
                continue
            if parse_variant(p["title"], v["title"], _anchor_date(v, p).date()).ok:
                ok += 1
            else:
                bad += 1
    assert ok == 81 and bad == 0
