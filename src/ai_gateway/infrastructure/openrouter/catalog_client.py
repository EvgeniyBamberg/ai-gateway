"""Fetch the video model catalog from OpenRouter. Public endpoint: no API key needed."""

from __future__ import annotations

from typing import Any

import httpx

from ai_gateway.application.catalog import CatalogSnapshot
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.infrastructure.openrouter.sku_parser import parse_model

VIDEO_MODELS_URL = "https://openrouter.ai/api/v1/videos/models"


class OpenRouterVideoCatalog:
    def __init__(self, client: httpx.AsyncClient, url: str = VIDEO_MODELS_URL) -> None:
        self._client = client
        self._url = url

    async def fetch(self) -> CatalogSnapshot:
        response = await self._client.get(self._url, timeout=15.0)
        response.raise_for_status()
        models: list[dict[str, Any]] = response.json()["data"]

        variants: list[ModelVariant] = []
        skipped: list[str] = []
        for raw in models:
            parsed = parse_model(raw)
            variants.extend(parsed.variants)
            skipped.extend(parsed.notes)
        return CatalogSnapshot(tuple(variants), tuple(skipped))
