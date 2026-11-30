"""ASGI entry point: `uvicorn ai_gateway.api.main:app` (or `uv run ai-gateway serve`)."""

import logging

from ai_gateway.api.app import create_app
from ai_gateway.api.bootstrap import production_container
from ai_gateway.infrastructure.settings import Settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

_settings = Settings()
app = create_app(production_container, media_dir=_settings.media_dir, web_dir=_settings.web_dir)
