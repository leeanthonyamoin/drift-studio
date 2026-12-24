"""Settings that matter when the backend runs behind the Cloudflare Worker with a hosted database."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from starlette.requests import Request

from app import db as app_db
from app import ratelimit
from app.config import Settings, get_settings
from app.main import create_app
from app.models import utcnow
from app.ratelimit import RateLimiter, client_ip


def request(**headers: str) -> Request:
    raw = [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": ("10.0.0.1", 1234)})


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_hosted_postgres_addresses_use_psycopg(scheme):
    settings = Settings(_env_file=None, database_url=f"{scheme}://u:p@db.example/drift?sslmode=require")
    assert settings.database_url == "postgresql+psycopg://u:p@db.example/drift?sslmode=require"


def test_other_databases_are_left_alone():
    assert Settings(_env_file=None, database_url="sqlite:///./local-dev.db").database_url == "sqlite:///./local-dev.db"


def test_visitor_ip_is_believed_only_with_the_proxy_token():
    settings = Settings(_env_file=None, proxy_token="secret")
    assert client_ip(request(x_proxy_token="secret", x_visitor_ip="203.0.113.9"), settings) == "203.0.113.9"
    assert client_ip(request(x_proxy_token="wrong", x_visitor_ip="203.0.113.9"), settings) == "direct"
    assert client_ip(request(x_visitor_ip="203.0.113.9"), settings) == "direct"


def test_no_proxy_token_set_means_the_header_is_ignored():
    settings = Settings(_env_file=None, proxy_token="")
    assert client_ip(request(x_proxy_token="", x_visitor_ip="203.0.113.9"), settings) == "10.0.0.1"


def test_requests_past_the_worker_share_one_limit_whatever_ip_they_claim():
    settings = Settings(_env_file=None, proxy_token="secret", trust_proxy_headers=True)
    claims = [request(x_forwarded_for=f"198.51.100.{i}", cf_connecting_ip=f"198.51.100.{i}") for i in range(3)]
    assert {client_ip(r, settings) for r in claims} == {"direct"}


SAFE = {"proxy_token": "p" * 32, "ip_hash_salt": "a-salt", "database_url": "postgresql://u:hunter2@db.example/drift"}


def test_production_starts_with_safe_settings():
    assert Settings(_env_file=None, cookie_secure=True, **SAFE).cookie_secure


@pytest.mark.parametrize(
    "unsafe, named",
    [
        ({"proxy_token": ""}, "PROXY_TOKEN"),
        ({"ip_hash_salt": "change-me"}, "IP_HASH_SALT"),
        ({"admin_password": "short"}, "ADMIN_PASSWORD"),
        ({"chat_enabled": True, "assistant_service_token": ""}, "ASSISTANT_SERVICE_TOKEN"),
    ],
)
def test_production_refuses_unsafe_settings_without_printing_secrets(unsafe, named):
    with pytest.raises(ValueError, match=named) as err:
        Settings(_env_file=None, cookie_secure=True, **{**SAFE, **unsafe})
    assert "hunter2" not in str(err.value)


def test_api_docs_are_off_in_production(engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "cookie_secure", True)
    client = TestClient(create_app(run_lifespan=False))
    assert client.get("/api/docs").status_code == client.get("/api/v1/openapi.json").status_code == 404


def test_limits_survive_a_restart_and_are_kept_apart(engine):
    assert RateLimiter(1, 10, "login").allow("1.2.3.4")
    assert not RateLimiter(1, 10, "login").allow("1.2.3.4")  # a new limiter, as after a restart
    assert RateLimiter(1, 10, "chat").allow("1.2.3.4")


def test_requests_at_the_same_moment_are_counted_one_by_one(tmp_path, monkeypatch):
    # SQLite queues writers, which hides the gap Postgres has, so watch for checks that overlap.
    eng = create_engine(f"sqlite:///{tmp_path / 'limits.db'}")  # a file, so each thread has its own connection
    app_db.configure(eng)
    app_db.init_db()
    limiter, together = RateLimiter(3, 100, "login"), Barrier(8)
    inside, overlaps = [], []

    def slow_clock():
        inside.append(1)
        time.sleep(0.02)
        overlaps.append(len(inside))
        inside.pop()
        return utcnow()

    monkeypatch.setattr(ratelimit, "utcnow", slow_clock)

    def attempt(_: int) -> bool:
        together.wait()
        return limiter.allow("1.2.3.4")

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(attempt, range(8))) == 3
    assert max(overlaps) == 1
    eng.dispose()
