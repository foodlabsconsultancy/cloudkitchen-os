from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a local .env file).

    Secrets have no defaults: the app refuses to start without them.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"

    # Runtime connection: a NON-superuser role, so PostgreSQL row-level security applies.
    database_url: str
    # Migrations run as the table owner. Falls back to database_url.
    migration_database_url: str | None = None

    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 60

    redis_url: str = "redis://localhost:6379/0"
    ollama_host: str = "http://localhost:11434"

    # Razorpay: leave unset until you have sandbox keys; payment endpoints then answer 503.
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None
    razorpay_api_base: str = "https://api.razorpay.com/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
