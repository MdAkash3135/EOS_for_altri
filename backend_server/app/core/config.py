"""Application settings, read from the environment (12-factor)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://eos:eos@localhost:5544/eos"
    # "Now" for the whole app. Never read the system clock for business time.
    app_now: str = "2026-11-11T15:00:00Z"
    # frozen  -> now() is always APP_NOW (tests, rules report)
    # running -> now() starts at APP_NOW when the process boots and moves forward
    #            in real time, so meeting timers tick.
    clock_mode: Literal["frozen", "running"] = "running"
    jwt_secret: str = Field(default="dev-only-secret-change-me-in-production-0123", min_length=32)
    jwt_ttl_hours: int = 12
    cors_origins: str = "http://localhost:3100,http://127.0.0.1:3100"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
