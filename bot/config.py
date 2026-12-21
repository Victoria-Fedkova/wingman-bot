from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_token: str
    openai_api_key: str
    openai_model: str = "gpt-4o-mini"
    openai_timeout: float = 45.0

    # Empty -> long polling. On Render the public URL is picked up automatically.
    webhook_url: str | None = Field(None, validation_alias=AliasChoices("WEBHOOK_URL", "RENDER_EXTERNAL_URL"))
    webhook_secret: str | None = None
    port: int = 8080

    requests_per_hour: int = 30  # AI calls per user per hour
    date_turns: int = 6          # messages in a practice date before feedback
    max_history_chars: int = 6000
    # Optional file that keeps users' conversations across restarts. Needs a persistent disk
    # (Render's free plan has none, so state resets when the instance restarts or sleeps).
    state_file: Path | None = None
    max_concurrent_updates: int = 64  # updates handled at once (each user's still in order)
