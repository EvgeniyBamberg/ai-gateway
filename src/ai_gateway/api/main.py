"""ASGI entry point: `uvicorn ai_gateway.api.main:app` (or `uv run ai-gateway serve`)."""

from ai_gateway.api.app import create_app
from ai_gateway.api.bootstrap import production_container

app = create_app(production_container)
