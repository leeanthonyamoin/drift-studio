from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # str_strip_whitespace: a .env saved with Windows line endings leaves "\r" on every value.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", str_strip_whitespace=True)

    # OpenAI (Chat Completions with function tools).
    openai_api_key: str = ""
    openai_model: str = ""
    # Only for reasoning models, e.g. "low". Leave empty to not send reasoning_effort.
    openai_reasoning_effort: str = ""
    openai_max_completion_tokens: int = 4096
    # Ask OpenAI to keep completions in its dashboard (store=true). Off: chats may hold personal data.
    openai_store: bool = False

    # Shared secret with the backend. Empty = every turn is refused, so the
    # service is never open by accident.
    assistant_service_token: str = ""
    # Longest history accepted in one turn (the backend caps turns per conversation).
    max_turn_messages: int = 400


@lru_cache
def get_settings() -> Settings:
    return Settings()
