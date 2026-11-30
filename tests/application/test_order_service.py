import uuid
from datetime import timedelta

import pytest

from ai_gateway.application.errors import OrderNotFound, UnknownTariff
from ai_gateway.application.orders import Outcome
from ai_gateway.domain.errors import InvalidOrderState, NoVariantAvailable
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import OrderStatus
from tests.application.world import TARIFF, VEO_FAST_720, VEO_LITE_720, World
from tests.domain.factories import PROMPT


async def test_create_persists_order_with_tariff_price(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    stored = await world.service.get(order.id)
    assert stored.tariff.price == Money.usd(24)
    assert stored.status is OrderStatus.IN_PROGRESS


async def test_unknown_tariff_is_rejected(world: World) -> None:
    with pytest.raises(UnknownTariff):
        await world.service.create("agency-1", "8k-ultra", PROMPT)


async def test_missing_order_is_reported(world: World) -> None:
    with pytest.raises(OrderNotFound):
        await world.service.get(uuid.uuid4())


async def test_attempt_goes_to_cheapest_good_variant(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    ticket = await world.service.start_attempt(order.id)
    assert ticket.variant_id == VEO_LITE_720.id
    assert ticket.cost == Money.usd("0.40")
    assert ticket.fallbacks == (VEO_FAST_720.id,)
    assert ticket.attempt_no == 1


async def test_full_flow_reject_then_accept_bills_the_customer_once(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    await world.service.start_attempt(order.id)
    await world.service.report_result(order.id, Outcome.REJECTED, latency_ms=40_000)
    await world.service.start_attempt(order.id)
    done = await world.service.report_result(order.id, Outcome.ACCEPTED, latency_ms=50_000)

    assert done.status is OrderStatus.ACCEPTED
    assert done.spent() == Money.usd("0.80")
    assert done.amount_due() == Money.usd(24)


async def test_review_results_feed_variant_statistics(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    await world.service.start_attempt(order.id)
    await world.service.report_result(order.id, Outcome.REJECTED, latency_ms=30_000)

    stats = world.states.acceptance[VEO_LITE_720.id]
    assert (stats.attempts, stats.accepted) == (1, 0)
    assert world.states.latency[VEO_LITE_720.id] < VEO_LITE_720.latency_ms


async def test_provider_errors_open_the_breaker_and_routing_moves_on(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    for _ in range(3):
        await world.service.start_attempt(order.id)
        await world.service.report_result(order.id, Outcome.ERROR)

    ticket = await world.service.start_attempt(order.id)
    assert ticket.variant_id == VEO_FAST_720.id
    order_now = await world.service.get(order.id)
    # three errors cost nothing: only the new running attempt is reserved
    assert order_now.spent() == ticket.cost


async def test_breaker_lets_variant_back_after_cooldown(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    for _ in range(3):
        await world.service.start_attempt(order.id)
        await world.service.report_result(order.id, Outcome.ERROR)
    world.clock.current += timedelta(minutes=5)

    ticket = await world.service.start_attempt(order.id)
    assert ticket.variant_id == VEO_LITE_720.id


async def test_closed_order_is_reported_as_closed_not_as_no_variant(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    await world.service.give_up(order.id)
    with pytest.raises(InvalidOrderState):
        await world.service.start_attempt(order.id)


async def test_no_variant_when_every_model_is_broken(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    for _ in range(6):  # 3 errors on each of the two variants
        await world.service.start_attempt(order.id)
        await world.service.report_result(order.id, Outcome.ERROR)
    with pytest.raises(NoVariantAvailable):
        await world.service.start_attempt(order.id)


async def test_failed_use_case_does_not_persist_half_changes(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    await world.service.start_attempt(order.id)
    commits = world.db.commits
    with pytest.raises(InvalidOrderState):
        await world.service.start_attempt(order.id)  # one attempt is already running
    assert world.db.commits == commits
    assert len((await world.service.get(order.id)).attempts) == 1


async def test_catalog_templates_are_never_mutated(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    await world.service.start_attempt(order.id)
    await world.service.report_result(order.id, Outcome.ERROR)
    assert VEO_LITE_720.breaker.consecutive_failures == 0
