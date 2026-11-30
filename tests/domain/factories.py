"""Test builders: one place to create valid domain objects, tests override only what matters."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from ai_gateway.domain.budget import Budget
from ai_gateway.domain.money import Money
from ai_gateway.domain.provider import Modality, Provider, ProviderId
from ai_gateway.domain.request import GenerationRequest, Strategy

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def provider(
    pid: str,
    price: str = "0.01",
    latency_ms: float = 500.0,
    modality: Modality = Modality.TEXT,
) -> Provider:
    return Provider(
        id=ProviderId(pid),
        model=f"{pid}-model",
        modality=modality,
        price_per_unit=Money.usd(price),
        latency_ms=latency_ms,
    )


def request(
    units: str = "1",
    strategy: Strategy = Strategy.BALANCED,
    modality: Modality = Modality.TEXT,
    max_latency_ms: float | None = None,
) -> GenerationRequest:
    return GenerationRequest(
        project="demo",
        modality=modality,
        units=Decimal(units),
        strategy=strategy,
        max_latency_ms=max_latency_ms,
    )


def budget(limit: str = "100") -> Budget:
    return Budget(project="demo", limit=Money.usd(limit))
