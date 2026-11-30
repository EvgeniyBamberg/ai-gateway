"""Runtime settings from environment / .env. Defaults match docker-compose.yml for local dev."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GATEWAY_", extra="ignore")

    database_url: str = "mysql+aiomysql://gateway:gateway-dev@127.0.0.1:3306/gateway"
    redis_url: str = "redis://127.0.0.1:6379/0"
    catalog_refresh_s: int = 600
