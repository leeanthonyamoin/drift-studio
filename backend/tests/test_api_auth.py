"""Owner login: cookie session, logout, cross-site protection and the switch-off."""

import re

import pytest
from sqlalchemy import delete, select

from app import auth
from app.api import auth as auth_api
from app.config import Settings, get_settings
from app.models import OwnerAccount
from app.ratelimit import RateLimiter
from tests.conftest import PASSWORD, SAME_SITE

LOGIN = "/api/v1/auth/login"


def login(client, password=PASSWORD, headers=SAME_SITE):
    return client.post(LOGIN, json={"username": "admin", "password": password}, headers=headers)


def test_login_sets_an_httponly_cookie_and_me_works(client):
    res = login(client)
    assert res.status_code == 200 and res.json() == {"username": "admin"}
    cookie = res.headers["set-cookie"].lower()
    assert "drift_owner=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie
    assert client.get("/api/v1/auth/me").json() == {"username": "admin"}


def test_wrong_password_is_refused(client):
    assert login(client, "nope").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_ends_the_session_on_the_server(client):
    login(client)
    token = client.cookies.get("drift_owner")
    assert client.post("/api/v1/auth/logout", headers=SAME_SITE).status_code == 204
    client.cookies.set("drift_owner", token, path="/api")  # even a kept copy of the cookie is dead
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_from_another_site_is_blocked(client):
    assert login(client, headers={"origin": "https://evil.example"}).status_code == 403
    assert login(client, headers={}).status_code == 403


def test_listed_frontend_origin_may_log_in(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "owner_allowed_origins", "http://localhost:5173")
    assert login(client, headers={"origin": "http://localhost:5173"}).status_code == 200


def test_wrong_username_is_refused(client):
    res = client.post(LOGIN, json={"username": "someone", "password": PASSWORD}, headers=SAME_SITE)
    assert res.status_code == 401


def test_only_a_hash_of_the_password_is_stored(client, db):
    row = db.scalars(select(OwnerAccount)).one()
    assert PASSWORD not in row.password_hash
    assert auth.hash_password(PASSWORD) != row.password_hash  # salted


def test_env_password_makes_the_first_account_only(db):
    assert not auth.create_first_account(db, Settings(_env_file=None, admin_password=""))
    assert auth.create_first_account(db, Settings(_env_file=None, admin_username="lee", admin_password="first-pass"))
    assert not auth.create_first_account(db, Settings(_env_file=None, admin_username="lee", admin_password="other-pass"))
    assert auth.check_password(db, "lee", "first-pass") and not auth.check_password(db, "lee", "other-pass")


def test_changing_the_password_ends_open_sessions(owner, db):
    auth.set_account(db, "admin", "a-new-password")
    assert owner.get("/api/v1/auth/me").status_code == 401
    assert login(owner).status_code == 401
    assert login(owner, "a-new-password").status_code == 200


def test_set_password_script_keeps_the_username(client, db, monkeypatch):
    from scripts import set_password

    monkeypatch.setattr("sys.argv", ["set_password"])
    monkeypatch.setattr(set_password, "times_leaked", lambda password: 0)  # no network in tests
    monkeypatch.setattr(set_password.getpass, "getpass", lambda prompt: "short")
    with pytest.raises(SystemExit):
        set_password.main()
    assert login(client).status_code == 200
    monkeypatch.setattr(set_password.getpass, "getpass", lambda prompt: "from-the-script")
    set_password.main()
    assert login(client, "from-the-script").json() == {"username": "admin"}


def test_no_account_switches_owner_login_off(client, db):
    db.execute(delete(OwnerAccount))
    db.commit()
    assert login(client).status_code == 404
    assert client.get("/api/v1/owner/summary").status_code == 404


def test_login_attempts_are_rate_limited(client, monkeypatch):
    monkeypatch.setattr(auth_api, "login_limiter", RateLimiter(2, 100))
    login(client, "a")
    login(client, "b")
    assert login(client).status_code == 429


def test_very_long_passwords_are_refused_unchecked(client):
    assert login(client, "x" * 257).status_code == 422


def test_every_owner_route_needs_a_session(client):
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    routes = [(method, path) for path, methods in paths.items() if path.startswith("/api/v1/owner") for method in methods]
    assert len(routes) > 30
    for method, path in routes:
        assert client.request(method, re.sub(r"{\w+}", "1", path), headers=SAME_SITE).status_code == 401, (method, path)


def test_owner_routes_need_a_session(client):
    for path in ("/api/v1/owner/summary", "/api/v1/owner/leads", "/api/v1/owner/classes", "/api/v1/owner/studio"):
        assert client.get(path).status_code == 401


def test_owner_changes_from_another_site_are_blocked(owner):
    res = owner.post("/api/v1/owner/faqs", json={"question": "Q?"}, headers={"origin": "https://evil.example"})
    assert res.status_code == 403
