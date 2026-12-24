"""Settings that matter when the backend runs behind the Cloudflare Worker with a hosted database."""

import pytest
from starlette.requests import Request

from app.config import Settings
from app.ratelimit import client_ip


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
    assert client_ip(request(x_proxy_token="wrong", x_visitor_ip="203.0.113.9"), settings) == "10.0.0.1"
    assert client_ip(request(x_visitor_ip="203.0.113.9"), settings) == "10.0.0.1"


def test_no_proxy_token_set_means_the_header_is_ignored():
    settings = Settings(_env_file=None, proxy_token="")
    assert client_ip(request(x_proxy_token="", x_visitor_ip="203.0.113.9"), settings) == "10.0.0.1"
