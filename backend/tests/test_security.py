"""The request guard, two-step login, the audit log, alerts and limits on what a visitor or the model can save."""

import json

import httpx
import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import alerts, auth
from app import db as app_db
from app.api import public
from app.chat.service import new_conversation
from app.chat.tools import MAX_LEADS_PER_DAY, MAX_WRITES_PER_TURN, ToolContext, run_tool
from app.config import Settings, get_settings
from app.manage import classes
from app.models import AuditEvent, ClassBooking, Lead
from tests.conftest import NOW, PASSWORD, SAME_SITE
from tests.test_manage_classes import form

LOGIN = "/api/v1/auth/login"
HOME = "/api/v1/public/home"
TOKEN = "t" * 32


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    """Alerts that would go out. Throttling starts fresh in every test."""
    out: list[str] = []
    monkeypatch.setattr(alerts, "_last", {})
    monkeypatch.setattr(alerts, "_post", lambda url, text: out.append(text))
    monkeypatch.setattr(get_settings(), "alert_webhook_url", "https://discord.example/hook")
    return out


def actions(db):
    db.expire_all()
    return list(db.scalars(select(AuditEvent.action).order_by(AuditEvent.id)))


def login(client, password=PASSWORD, code=""):
    return client.post(LOGIN, json={"username": "admin", "password": password, "code": code}, headers=SAME_SITE)


def test_every_answer_is_uncacheable_and_not_sniffed(client):
    for res in (client.get(HOME), client.get("/api/v1/owner/leads")):
        assert res.headers["cache-control"] == "no-store" and res.headers["x-content-type-options"] == "nosniff"


def test_requests_that_skip_the_worker_are_refused(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "proxy_token", TOKEN)
    assert client.get(HOME).status_code == 403
    assert login(client).status_code == 403
    assert client.get(HOME, headers={"x-proxy-token": TOKEN}).status_code == 200
    assert client.get("/healthz").status_code == 200  # the host's health check


def test_widgets_elsewhere_reach_the_public_api_only(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "proxy_token", TOKEN)
    monkeypatch.setattr(get_settings(), "widget_allowed_origins", "https://partner.example")
    assert client.get(HOME).status_code == 200
    assert login(client).status_code == client.get("/api/v1/owner/leads").status_code == 403


def test_huge_bodies_are_refused_with_or_without_a_length(client):
    big = b'{"message": "' + b"x" * 300_000 + b'"}'
    headers = {"content-type": "application/json"}
    assert client.post("/api/v1/chat", content=big, headers=headers).status_code == 413
    assert client.post("/api/v1/chat", content=(big[i : i + 50_000] for i in range(0, len(big), 50_000)), headers=headers).status_code == 413


def test_a_crash_is_reported_once_without_details(client, monkeypatch, sent):
    def boom(*args):
        raise RuntimeError("ana@example.com")

    monkeypatch.setattr(public.public_views, "home", boom)
    quiet = TestClient(client.app, raise_server_exceptions=False)
    for _ in range(2):
        res = quiet.get(HOME)
        assert res.status_code == 500 and "ana" not in res.text
    alerts_done(sent)
    assert len(sent) == 1 and "/public/home" in sent[0] and "ana" not in sent[0]


def alerts_done(sent):
    import time

    for _ in range(100):
        if sent:
            return
        time.sleep(0.01)


def test_failed_logins_are_logged_and_raise_an_alert(client, db, sent):
    for _ in range(9):
        login(client, "nope")
    assert not sent
    login(client, "nope")
    alerts_done(sent)
    assert "guessing" in sent[0]
    assert actions(db).count("login failed") == 10


def test_owner_changes_are_logged_but_not_reads_or_refusals(owner, db):
    owner.get("/api/v1/owner/faqs")
    assert owner.post("/api/v1/owner/faqs", json={"question": ""}).status_code == 422
    assert owner.post("/api/v1/owner/faqs", json={"question": "Is there parking for vans?"}).status_code == 201
    assert actions(db)[-2:] == ["login", "POST /api/v1/owner/faqs"]
    assert db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc())).first().username == "admin"


def test_two_step_login(client, monkeypatch):
    secret = pyotp.random_base32()
    monkeypatch.setattr(get_settings(), "owner_totp_secret", secret)
    monkeypatch.setattr(auth, "_last_code", "")
    code = pyotp.TOTP(secret).now()
    wrong = f"{(int(code) + 1) % 10**6:06}"
    assert login(client, "nope").status_code == 401  # never hints at the code before the password is right
    assert login(client).status_code == 428
    assert login(client, code=wrong).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert login(client, code=code).status_code == 200
    assert login(client, code=code).status_code == 401  # each code works once


@pytest.mark.parametrize("bad", [{"widget_allowed_origins": "*"}, {"owner_allowed_origins": "https://*.example"}, {"owner_totp_secret": "not base32!"}])
def test_unsafe_settings_are_refused(bad):
    with pytest.raises(ValueError):
        Settings(_env_file=None, **bad)


def test_a_filled_in_hidden_field_books_nothing(client, db):
    row = classes.create(db, form(db, capacity="3"))
    body = {"name": "Bot", "contact": "bot@example.com", "leave_empty": "https://spam.example"}
    assert client.post(f"/api/v1/public/classes/{row.id}/bookings", json=body).status_code == 422
    assert db.query(ClassBooking).count() == 0


@pytest.mark.parametrize("price", ["nan", "inf"])
def test_prices_must_be_real_numbers(owner, price):
    body = {"coach_ids": [1], "style": "HOUSE", "class_date": "2026-12-30", "start_time": "19:00", "price_php": price, "capacity": "5"}
    assert owner.post("/api/v1/owner/classes", json=body).status_code == 422


def handoff(ctx, reason="complaint"):
    output, _ = run_tool(ctx, "handoff_to_staff", {"reason": reason, "question": "Q", "contact": "ana@example.com"})
    return json.loads(output)


def test_the_model_can_only_save_so_much(db):
    conv = new_conversation(db, ip_hash="visitor")
    ctx = ToolContext(db=db, conversation_id=conv.id, now=NOW)
    results = [handoff(ctx) for _ in range(MAX_WRITES_PER_TURN + 1)]
    assert all(r.get("saved") for r in results[:-1]) and "Limit reached" in results[-1]["error"]

    db.add_all(Lead(conversation_id=conv.id, kind="handoff") for _ in range(MAX_LEADS_PER_DAY))
    db.commit()
    again = new_conversation(db, ip_hash="visitor")  # a new chat doesn't reset the day
    assert "Limit reached" in handoff(ToolContext(db=db, conversation_id=again.id, now=NOW))["error"]
    other = new_conversation(db, ip_hash="someone else")
    assert handoff(ToolContext(db=db, conversation_id=other.id, now=NOW))["saved"]


def test_person_data_finds_and_deletes_one_persons_records(db, monkeypatch, capsys):
    from scripts import person_data

    row = classes.create(db, form(db, capacity="9"))
    for contact in ("ana@example.com", "ben@example.com"):
        conv = new_conversation(db)
        run_tool(ToolContext(db=db, conversation_id=conv.id, now=NOW), "handoff_to_staff", {"reason": "refund", "question": "Q", "contact": contact})
        db.add(ClassBooking(class_id=row.id, name="X", contact=contact))
    db.commit()
    monkeypatch.setattr("sys.argv", ["person_data", "ANA@example.com", "--delete"])
    monkeypatch.setattr("builtins.input", lambda prompt: "yes")
    person_data.main()
    assert "ben@example.com" not in capsys.readouterr().out
    db.expire_all()
    assert [b.contact for b in db.query(ClassBooking)] == [lead.contact for lead in db.query(Lead)] == ["ben@example.com"]


def test_leaked_passwords_are_refused_and_only_a_hash_prefix_is_sent(client, monkeypatch):
    from scripts import set_password

    asked = []

    def answer(url, **kwargs):
        asked.append(url)
        return httpx.Response(200, text="1E4C9B93F3F0682250B6CF8331B7EE68FD8:9\r\n", request=httpx.Request("GET", url))

    monkeypatch.setattr(set_password.httpx, "get", answer)
    assert set_password.times_leaked("password") == 9 and set_password.times_leaked("something else") == 0
    assert asked[0].endswith("/5BAA6")
