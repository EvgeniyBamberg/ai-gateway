"""End to end without network: real API response -> parser -> tariffs from config."""

import json
from typing import Any

import httpx

from ai_gateway.application.tariffs import TariffDefinition, build_tariffs
from ai_gateway.domain.money import Money
from ai_gateway.domain.tariff import QualityClass
from ai_gateway.domain.video import Resolution, VideoSpec
from ai_gateway.infrastructure.openrouter.catalog_client import (
    VIDEO_MODELS_URL,
    OpenRouterVideoCatalog,
)
from ai_gateway.infrastructure.tariff_config import load_tariff_definitions

AGREED_PRICES = {
    "720p-economy": 9,
    "720p-premium": 24,
    "1080p-economy": 20,
    "1080p-premium": 29,
    "4k-economy": 72,
    "4k-premium": 144,
}


def catalog_over(raw_catalog: dict[str, Any]) -> OpenRouterVideoCatalog:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == VIDEO_MODELS_URL
        return httpx.Response(200, content=json.dumps(raw_catalog))

    return OpenRouterVideoCatalog(httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_real_catalog_gives_the_agreed_price_table(raw_catalog: dict[str, Any]) -> None:
    snapshot = await catalog_over(raw_catalog).fetch()
    result = build_tariffs(load_tariff_definitions(), snapshot.variants)

    assert result.unavailable == ()
    assert {t.code: t.price for t in result.tariffs} == {
        code: Money.usd(p) for code, p in AGREED_PRICES.items()
    }


async def test_snapshot_reports_what_was_skipped(raw_catalog: dict[str, Any]) -> None:
    snapshot = await catalog_over(raw_catalog).fetch()
    assert any("seedance" in note for note in snapshot.skipped)


def test_missing_reference_model_makes_tariff_unavailable() -> None:
    definition = TariffDefinition(
        code="ghost",
        quality=QualityClass.ECONOMY,
        spec=VideoSpec(Resolution.P720, 8),
        reference_model="vendor/removed-model",
    )
    result = build_tariffs([definition], [])
    assert result.tariffs == ()
    assert "not in catalog" in result.unavailable[0]


async def test_unsupported_duration_makes_tariff_unavailable(raw_catalog: dict[str, Any]) -> None:
    snapshot = await catalog_over(raw_catalog).fetch()
    definition = TariffDefinition(
        code="veo-10s",
        quality=QualityClass.PREMIUM,
        spec=VideoSpec(Resolution.P720, 10),  # Veo renders only 4, 6 or 8 seconds
        reference_model="google/veo-3.1-fast",
    )
    result = build_tariffs([definition], snapshot.variants)
    assert "cannot render 10s" in result.unavailable[0]
