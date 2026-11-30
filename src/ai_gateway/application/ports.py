"""Ports: what use cases need from the outside world. Adapters live in infrastructure/."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from ai_gateway.domain.order import Order
from ai_gateway.domain.tariff import Tariff
from ai_gateway.domain.variant import ModelVariant, VariantId
from ai_gateway.domain.video import VideoSpec


class OrderRepository(Protocol):
    async def add(self, order: Order) -> None: ...

    async def get(self, order_id: UUID, *, for_update: bool = False) -> Order | None:
        """for_update=True locks the order until commit: no two attempts start at once."""
        ...

    async def save(self, order: Order) -> None: ...

    async def recent(self, limit: int) -> list[Order]: ...


class UnitOfWork(Protocol):
    """One transaction. Leaving the block without commit() rolls everything back."""

    @property
    def orders(self) -> OrderRepository: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...


UnitOfWorkFactory = Callable[[], UnitOfWork]


class VariantStateStore(Protocol):
    """Shared live state of variants (health, latency, acceptance) across all workers."""

    async def hydrate(self, templates: Sequence[ModelVariant]) -> list[ModelVariant]:
        """Fresh copies of catalog templates with current state. Templates are never mutated."""
        ...

    async def save_health(self, variant: ModelVariant) -> None: ...

    async def record_review(self, variant_id: VariantId, accepted: bool) -> None:
        """Atomic counter update: concurrent reviews must not lose increments."""
        ...


class TariffBook(Protocol):
    def tariffs(self) -> Sequence[Tariff]: ...

    def tariff(self, code: str) -> Tariff | None: ...

    def variants(self) -> Sequence[ModelVariant]: ...

    def variant(self, variant_id: VariantId) -> ModelVariant | None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class GeneratedClip:
    url: str  # where the UI can play it
    local_path: str | None  # file on disk for frame extraction, if downloaded
    latency_ms: float


class VideoGenerator(Protocol):
    async def generate(self, model: str, prompt: str, spec: VideoSpec) -> GeneratedClip:
        """Raises GenerationFailed when the provider produced no clip."""
        ...


@dataclass(frozen=True, slots=True)
class Review:
    accepted: bool
    note: str


class DefectChecker(Protocol):
    async def review(self, clip: GeneratedClip, prompt: str) -> Review: ...


class OrderQueue(Protocol):
    async def enqueue(self, order_id: UUID) -> None: ...
