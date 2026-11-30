import asyncio

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine

from ai_gateway.application.orders import AttemptTicket, OrderService, Outcome
from ai_gateway.domain.errors import InvalidOrderState
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Order, OrderStatus
from ai_gateway.infrastructure.mysql.tables import attempts
from ai_gateway.infrastructure.mysql.uow import SqlUnitOfWork
from tests.application.world import TARIFF
from tests.domain.factories import PROMPT

pytestmark = pytest.mark.integration


async def test_order_survives_a_roundtrip_through_mysql(service: OrderService) -> None:
    order = await service.create("agency-1", TARIFF.code, PROMPT)
    await service.start_attempt(order.id)
    await service.report_result(order.id, Outcome.REJECTED, latency_ms=40_000)
    await service.start_attempt(order.id)
    await service.report_result(order.id, Outcome.ACCEPTED, latency_ms=45_000)

    stored = await service.get(order.id)
    assert stored.status is OrderStatus.ACCEPTED
    assert stored.spent() == Money.usd("0.80")
    assert stored.tariff == TARIFF  # price snapshot is intact
    assert [a.status for a in stored.attempts] == ["rejected", "accepted"]


async def test_without_commit_nothing_is_written(engine: AsyncEngine) -> None:
    order = Order(customer="agency-1", tariff=TARIFF, prompt=PROMPT)
    async with SqlUnitOfWork(engine) as uow:
        await uow.orders.add(order)  # no commit
    async with SqlUnitOfWork(engine) as uow:
        assert await uow.orders.get(order.id) is None


async def test_concurrent_attempts_on_one_order_start_exactly_one(
    service: OrderService, engine: AsyncEngine
) -> None:
    """The row lock (SELECT ... FOR UPDATE) serializes the two requests: the second one waits,
    then sees the running attempt and is refused. Without the lock both would read 'no running
    attempt' and race on the insert."""
    order = await service.create("agency-1", TARIFF.code, PROMPT)

    results = await asyncio.gather(
        *(service.start_attempt(order.id) for _ in range(5)), return_exceptions=True
    )

    tickets = [r for r in results if isinstance(r, AttemptTicket)]
    refused = [r for r in results if isinstance(r, InvalidOrderState)]
    assert (len(tickets), len(refused)) == (1, 4), results
    async with engine.connect() as conn:
        count = await conn.scalar(select(func.count()).select_from(attempts))
    assert count == 1
