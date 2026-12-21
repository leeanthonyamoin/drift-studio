from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # str_strip_whitespace: a .env saved with Windows line endings leaves "\r" on every value.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", str_strip_whitespace=True)

    database_url: str = "postgresql+psycopg://studio:studio@localhost:5432/studio"

    # OpenAI (Chat Completions with function tools).
    openai_api_key: str = ""
    openai_model: str = ""
    # Only for reasoning models, e.g. "low". Leave empty to not send reasoning_effort.
    openai_reasoning_effort: str = ""
    openai_max_completion_tokens: int = 4096
    # Ask OpenAI to keep completions in its dashboard (store=true). Off: chats may hold personal data.
    openai_store: bool = False
    max_tool_rounds: int = 6

    admin_username: str = "admin"
    admin_password: str = ""

    # Drift Studio has no online class catalog: the Shopify class sync is off unless both are set.
    shopify_store_url: str = ""
    # Drift Studio's demo class schedule, loaded on every seed when the store sync is off.
    class_catalog_file: str = "data/products.json"
    sync_enabled: bool = False
    sync_interval_hours: float = 6

    # Other websites allowed to embed the chat widget (comma-separated origins,
    # e.g. "https://driftstudio.example,https://www.driftstudio.example"). Empty = this site only.
    widget_allowed_origins: str = ""

    rate_limit_per_minute: int = 8
    rate_limit_per_day: int = 150
    max_turns_per_conversation: int = 30
    max_message_chars: int = 1000
    trust_proxy_headers: bool = False
    ip_hash_salt: str = "change-me"

    timezone: str = "Asia/Manila"

    @property
    def widget_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.widget_allowed_origins.split(",") if o.strip()]

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
