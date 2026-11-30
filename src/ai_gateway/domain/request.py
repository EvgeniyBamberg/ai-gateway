"""What the client asks for. Immutable: a request never changes after it is accepted."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from ai_gateway.domain.provider import Modality


class Strategy(StrEnum):
    CHEAPEST = "cheapest"
    FASTEST = "fastest"
    BALANCED = "balanced"


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    project: str
    modality: Modality
    units: Decimal
    strategy: Strategy = Strategy.BALANCED
    max_latency_ms: float | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.units <= 0:
            raise ValueError(f"units must be positive, got {self.units}")
        if not self.project.strip():
            raise ValueError("project cannot be empty")
