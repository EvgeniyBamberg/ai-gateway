"""Runtime settings from environment / .env. Defaults match docker-compose.yml for local dev."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GATEWAY_", extra="ignore")

    # simulation: free placeholder clips and random reviews, safe for a public demo.
    # live: real OpenRouter generation and defect checks, costs money per attempt.
    mode: Literal["simulation", "live"] = "simulation"

    database_url: str = "mysql+aiomysql://gateway:gateway-dev@127.0.0.1:3306/gateway"
    redis_url: str = "redis://127.0.0.1:6379/0"
    rabbitmq_url: str = "amqp://guest:guest@127.0.0.1:5672/"
    catalog_refresh_s: int = 600

    # Run the queue consumer inside the API process (simple single-process deploy).
    run_worker: bool = True
    media_dir: Path = REPO_ROOT / "var" / "media"
    web_dir: Path = REPO_ROOT / "web" / "dist"
