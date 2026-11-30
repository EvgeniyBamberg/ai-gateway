"""Provider entity: one model at one vendor that can serve one modality."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from ai_gateway.domain.circuit_breaker import CircuitBreaker
from ai_gateway.domain.money import Money

# Weight of the newest latency sample in the moving average (EWMA).
_LATENCY_SMOOTHING = 0.2


class Modality(StrEnum):
    TEXT = "text"  # unit = 1K tokens
    IMAGE = "image"  # unit = one image
    VIDEO = "video"  # unit = one second of video


@dataclass(frozen=True, slots=True)
class ProviderId:
    value: str

    def __post_init__(self) -> None:
        if not self.value.strip():
            raise ValueError("ProviderId cannot be empty")


@dataclass(slots=True)
class Provider:
    id: ProviderId
    model: str
    modality: Modality
    price_per_unit: Money
    latency_ms: float
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)

    def cost_for(self, units: Decimal) -> Money:
        return self.price_per_unit * units

    def is_available(self, now: datetime) -> bool:
        return self.breaker.allows_request(now)

    def record_success(self, observed_latency_ms: float) -> None:
        self.latency_ms += _LATENCY_SMOOTHING * (observed_latency_ms - self.latency_ms)
        self.breaker.record_success()

    def record_failure(self, now: datetime) -> None:
        self.breaker.record_failure(now)
