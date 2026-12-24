from functools import lru_cache
from zoneinfo import ZoneInfo

import pyotp
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _origins(value: str) -> list[str]:
    return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]


class Settings(BaseSettings):
    # str_strip_whitespace: a .env saved with Windows line endings leaves "\r" on every value.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", str_strip_whitespace=True, hide_input_in_errors=True)

    database_url: str = "postgresql+psycopg://studio:studio@localhost:5432/studio"

    # The assistant service (assistant/). Only the backend calls it.
    assistant_url: str = "http://localhost:8001"
    assistant_service_token: str = ""
    assistant_timeout_seconds: float = 60
    max_tool_rounds: int = 6

    # The first owner login: copied into the database (password hashed) when it has none, then ignored.
    # Change it later with scripts/set_password.py. No account = every owner route is switched off (404).
    admin_username: str = "admin"
    admin_password: str = ""
    owner_session_hours: float = 12
    # Two-step login (optional): make one with scripts/totp_secret.py. Empty = password only.
    owner_totp_secret: str = ""
    # True when served over HTTPS (production). Local dev runs on plain http.
    cookie_secure: bool = False
    # Sites allowed to send owner requests besides this one (comma-separated), e.g. the
    # frontend's address when it is not proxied. Same-host requests are always allowed.
    owner_allowed_origins: str = ""
    login_attempts_per_minute: int = 5
    # Class bookings a visitor may try per minute (the per-day limit is rate_limit_per_day).
    booking_attempts_per_minute: int = 5

    # Drift Studio has no online class catalog: the Shopify class sync is off unless both are set.
    shopify_store_url: str = ""
    # Drift Studio's demo class schedule, loaded on the first start when the store sync is off.
    class_catalog_file: str = "data/products.json"
    sync_enabled: bool = False
    sync_interval_hours: float = 6

    # Other websites allowed to call the public and chat API from a browser (the
    # embedded widget), comma-separated. Empty = same-site only.
    widget_allowed_origins: str = ""
    # Where the frontend serves the widget script; shown in the owner's embed code.
    widget_script_url: str = "http://localhost:5173/widget/drift-chat.js"

    rate_limit_per_minute: int = 8
    rate_limit_per_day: int = 150
    max_turns_per_conversation: int = 30
    max_message_chars: int = 1000
    trust_proxy_headers: bool = False
    # Shared with the Cloudflare Worker in front of the site. Requests that carry it also carry the visitor's IP.
    proxy_token: str = ""
    ip_hash_salt: str = "change-me"

    timezone: str = "Asia/Manila"

    # A Discord or Slack webhook that hears about server errors and login guessing. Empty = only logged.
    alert_webhook_url: str = ""

    # The chat API. Off unless the assistant is running; the daily cap is for all visitors together.
    chat_enabled: bool = False
    chat_messages_per_day: int = 500

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        """COOKIE_SECURE=true means a real HTTPS deployment: refuse to start on unsafe defaults."""
        if not self.cookie_secure:
            return self
        problems = []
        if len(self.proxy_token) < 32 and not self.trust_proxy_headers:
            problems.append("PROXY_TOKEN must be at least 32 characters")
        if self.ip_hash_salt == "change-me":
            problems.append("IP_HASH_SALT is still the default")
        if "database_url" not in self.model_fields_set:
            problems.append("DATABASE_URL is not set")
        if self.admin_password and len(self.admin_password) < 12:
            problems.append("ADMIN_PASSWORD must be at least 12 characters")
        if self.chat_enabled and not self.assistant_service_token:
            problems.append("ASSISTANT_SERVICE_TOKEN is not set")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @field_validator("widget_allowed_origins", "owner_allowed_origins")
    @classmethod
    def _no_wildcard(cls, value: str) -> str:
        if "*" in value:
            raise ValueError("list each site's address; * is not allowed")
        return value

    @field_validator("owner_totp_secret")
    @classmethod
    def _usable_totp_secret(cls, value: str) -> str:
        if value:
            try:
                pyotp.TOTP(value).now()
            except ValueError:
                raise ValueError("not a valid secret; make one with python -m scripts.totp_secret") from None
        return value

    @field_validator("database_url")
    @classmethod
    def _use_psycopg(cls, url: str) -> str:
        """Hosts such as Neon hand out postgresql:// addresses; SQLAlchemy needs the driver named."""
        for scheme in ("postgres://", "postgresql://"):
            if url.startswith(scheme):
                return "postgresql+psycopg://" + url.removeprefix(scheme)
        return url

    @property
    def widget_origins(self) -> list[str]:
        return _origins(self.widget_allowed_origins)

    @property
    def owner_origins(self) -> list[str]:
        return _origins(self.owner_allowed_origins)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
