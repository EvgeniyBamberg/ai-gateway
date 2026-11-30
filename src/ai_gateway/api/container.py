"""What the HTTP layer needs at runtime. Production and tests build it differently."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field

from ai_gateway.application.orders import OrderService
from ai_gateway.application.ports import OrderQueue, TariffBook

HealthCheck = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class Container:
    orders: OrderService
    tariffs: TariffBook
    # None: orders are created but nobody runs them (manual flow over HTTP, tests).
    queue: OrderQueue | None = None
    mode: str = "simulation"
    health_checks: Mapping[str, HealthCheck] = field(default_factory=dict)
