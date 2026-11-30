"""Model variant: one model at one resolution with or without sound. Price depends on both."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from ai_gateway.domain.acceptance import AcceptanceStats
from ai_gateway.domain.circuit_breaker import CircuitBreaker
from ai_gateway.domain.money import Money
from ai_gateway.domain.video import Resolution, VideoSpec

# Weight of the newest generation-time sample in the moving average (EWMA).
_LATENCY_SMOOTHING = 0.2


@dataclass(frozen=True, slots=True)
class VariantId:
    value: str

    @classmethod
    def of(cls, model: str, resolution: Resolution, audio: bool) -> VariantId:
        return cls(f"{model}@{resolution}{'+audio' if audio else ''}")


@dataclass(slots=True)
class ModelVariant:
    model: str
    resolution: Resolution
    audio: bool
    price_per_second: Money
    # Discrete set: Veo renders only 4, 6 or 8 seconds, not "anything up to 8".
    durations_s: frozenset[int]
    latency_ms: float = 60_000.0
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    acceptance: AcceptanceStats = field(default_factory=AcceptanceStats)

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("model cannot be empty")
        if not self.durations_s or min(self.durations_s) <= 0:
            raise ValueError(f"{self.model}: durations must be positive, got {self.durations_s}")

    @property
    def id(self) -> VariantId:
        return VariantId.of(self.model, self.resolution, self.audio)

    def can_render(self, spec: VideoSpec) -> bool:
        return (
            spec.resolution is self.resolution
            and spec.audio == self.audio
            and spec.duration_s in self.durations_s
        )

    def attempt_cost(self, spec: VideoSpec) -> Money:
        return self.price_per_second * spec.duration_s

    def expected_cost_per_accepted(self, spec: VideoSpec) -> Money:
        """What one good clip costs on average: attempt cost / share of good clips."""
        return self.attempt_cost(spec) * (Decimal(1) / self.acceptance.rate())

    def is_available(self, now: datetime) -> bool:
        return self.breaker.allows_request(now)

    def record_generated(self, observed_latency_ms: float) -> None:
        self.latency_ms += _LATENCY_SMOOTHING * (observed_latency_ms - self.latency_ms)
        self.breaker.record_success()

    def record_error(self, now: datetime) -> None:
        self.breaker.record_failure(now)

    def record_review(self, accepted: bool) -> None:
        self.acceptance.record(accepted)
