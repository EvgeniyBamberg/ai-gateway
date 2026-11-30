"""Test builders. Prices are real OpenRouter per-second prices as of 2026-11-30 (with audio)."""

from __future__ import annotations

from datetime import UTC, datetime

from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Order
from ai_gateway.domain.tariff import QualityClass, Tariff
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.domain.video import Resolution, VideoSpec

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

GROK_LITE = "x-ai/grok-imagine-video-1.5-lite"
VEO_LITE = "google/veo-3.1-lite"
VEO_FAST = "google/veo-3.1-fast"
VEO = "google/veo-3.1"


def variant(
    model: str = "test/model",
    resolution: Resolution = Resolution.P720,
    price: str = "0.10",
    max_duration_s: int = 10,
    audio: bool = True,
    latency_ms: float = 60_000.0,
) -> ModelVariant:
    return ModelVariant(
        model=model,
        resolution=resolution,
        audio=audio,
        price_per_second=Money.usd(price),
        durations_s=frozenset(range(1, max_duration_s + 1)),
        latency_ms=latency_ms,
    )


def tariff(
    reference: ModelVariant,
    duration_s: int = 8,
    extra_models: tuple[str, ...] = (),
    quality: QualityClass = QualityClass.ECONOMY,
) -> Tariff:
    spec = VideoSpec(reference.resolution, duration_s, reference.audio)
    return Tariff.priced_by(
        code=f"{spec.resolution}-{quality}",
        quality=quality,
        spec=spec,
        reference=reference,
        extra_models=extra_models,
    )


PROMPT = "a cat barista making latte art, close-up"


def order(t: Tariff) -> Order:
    return Order(customer="agency-1", tariff=t, prompt=PROMPT)


def rejected_n_times(v: ModelVariant, attempts: int, accepted: int = 0) -> ModelVariant:
    for i in range(attempts):
        v.record_review(accepted=i < accepted)
    return v
