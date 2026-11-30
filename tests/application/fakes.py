"""In-memory adapters with the same semantics as the real ones that matter for use cases:
uncommitted changes are invisible, loaded objects are copies, templates are never mutated."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Sequence
from datetime import datetime
from types import TracebackType
from typing import Self
from uuid import UUID

from ai_gateway.domain.acceptance import AcceptanceStats
from ai_gateway.domain.circuit_breaker import CircuitBreaker
from ai_gateway.domain.order import Order
from ai_gateway.domain.tariff import Tariff
from ai_gateway.domain.variant import ModelVariant, VariantId


class InMemoryDb:
    def __init__(self) -> None:
        self.orders: dict[UUID, Order] = {}
        self.commits = 0


class InMemoryOrderRepository:
    def __init__(self, db: InMemoryDb) -> None:
        self._db = db
        self.pending: dict[UUID, Order] = {}

    async def add(self, order: Order) -> None:
        self.pending[order.id] = copy.deepcopy(order)

    async def get(self, order_id: UUID, *, for_update: bool = False) -> Order | None:
        found = self.pending.get(order_id) or self._db.orders.get(order_id)
        return copy.deepcopy(found) if found else None

    async def save(self, order: Order) -> None:
        self.pending[order.id] = copy.deepcopy(order)

    async def recent(self, limit: int) -> list[Order]:
        # dicts keep insertion order: newest = last inserted
        return [copy.deepcopy(o) for o in reversed(self._db.orders.values())][:limit]


class InMemoryUnitOfWork:
    def __init__(self, db: InMemoryDb) -> None:
        self._db = db
        self.orders = InMemoryOrderRepository(db)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.orders.pending.clear()  # anything not committed is dropped

    async def commit(self) -> None:
        self._db.orders.update(self.orders.pending)
        self.orders.pending.clear()
        self._db.commits += 1


class InMemoryStateStore:
    def __init__(self) -> None:
        self.breakers: dict[VariantId, CircuitBreaker] = {}
        self.latency: dict[VariantId, float] = {}
        self.acceptance: dict[VariantId, AcceptanceStats] = {}

    async def hydrate(self, templates: Sequence[ModelVariant]) -> list[ModelVariant]:
        return [
            dataclasses.replace(
                t,
                latency_ms=self.latency.get(t.id, t.latency_ms),
                breaker=copy.deepcopy(self.breakers.get(t.id, t.breaker)),
                acceptance=copy.deepcopy(self.acceptance.get(t.id, AcceptanceStats())),
            )
            for t in templates
        ]

    async def save_health(self, variant: ModelVariant) -> None:
        self.breakers[variant.id] = copy.deepcopy(variant.breaker)
        self.latency[variant.id] = variant.latency_ms

    async def record_review(self, variant_id: VariantId, accepted: bool) -> None:
        self.acceptance.setdefault(variant_id, AcceptanceStats()).record(accepted)


class StaticTariffBook:
    def __init__(self, tariffs: Sequence[Tariff], variants: Sequence[ModelVariant]) -> None:
        self._tariffs = {t.code: t for t in tariffs}
        self._variants = {v.id: v for v in variants}

    def tariffs(self) -> Sequence[Tariff]:
        return list(self._tariffs.values())

    def tariff(self, code: str) -> Tariff | None:
        return self._tariffs.get(code)

    def variants(self) -> Sequence[ModelVariant]:
        return list(self._variants.values())

    def variant(self, variant_id: VariantId) -> ModelVariant | None:
        return self._variants.get(variant_id)


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current
