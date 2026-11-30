"""A small in-memory world for use-case and HTTP tests."""

from __future__ import annotations

from dataclasses import dataclass

from ai_gateway.application.orders import OrderService
from tests.application.fakes import (
    FixedClock,
    InMemoryDb,
    InMemoryStateStore,
    InMemoryUnitOfWork,
    StaticTariffBook,
)
from tests.domain.factories import NOW, VEO_FAST, VEO_LITE, tariff, variant

# 720p premium tariff priced by Veo Fast ($0.80/attempt, cap $12, price $24);
# Veo Lite ($0.40/attempt) is allowed too and is cheaper, so it is picked first.
VEO_FAST_720 = variant(VEO_FAST, price="0.10", max_duration_s=8)
VEO_LITE_720 = variant(VEO_LITE, price="0.05", max_duration_s=8)
TARIFF = tariff(VEO_FAST_720, duration_s=8, extra_models=(VEO_LITE,))


@dataclass
class World:
    service: OrderService
    tariffs: StaticTariffBook
    db: InMemoryDb
    states: InMemoryStateStore
    clock: FixedClock


def make_world() -> World:
    db, states, clock = InMemoryDb(), InMemoryStateStore(), FixedClock(NOW)
    book = StaticTariffBook([TARIFF], [VEO_FAST_720, VEO_LITE_720])
    service = OrderService(
        uow=lambda: InMemoryUnitOfWork(db), tariffs=book, states=states, clock=clock
    )
    return World(service, book, db, states, clock)
