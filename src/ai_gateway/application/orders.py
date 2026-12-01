"""Order use cases: create, start an attempt, report its result, give up.

Every state change runs inside one transaction with the order row locked (for_update),
so two concurrent requests cannot both start an attempt on the same order.
Variant health is updated after the commit: if Redis hiccups, the order stays consistent.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from ai_gateway.application.errors import OrderNotFound, UnknownTariff
from ai_gateway.application.ports import (
    Clock,
    TariffBook,
    UnitOfWork,
    UnitOfWorkFactory,
    VariantStateStore,
)
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Order, OrderStatus
from ai_gateway.domain.routing import choose_variant
from ai_gateway.domain.variant import VariantId
from ai_gateway.domain.video import VideoSpec


class Outcome(StrEnum):
    ACCEPTED = "accepted"  # clip passed the defect check
    REJECTED = "rejected"  # clip generated, but defective
    ERROR = "error"  # provider failed, no clip


@dataclass(frozen=True, slots=True)
class AttemptTicket:
    """What the generation worker needs to run the attempt."""

    order_id: UUID
    attempt_no: int
    variant_id: VariantId
    model: str
    cost: Money
    fallbacks: tuple[VariantId, ...]
    prompt: str
    spec: VideoSpec


class OrderService:
    def __init__(
        self,
        uow: UnitOfWorkFactory,
        tariffs: TariffBook,
        states: VariantStateStore,
        clock: Clock,
    ) -> None:
        self._uow = uow
        self._tariffs = tariffs
        self._states = states
        self._clock = clock

    async def create(self, customer: str, tariff_code: str, prompt: str) -> Order:
        tariff = self._tariffs.tariff(tariff_code)
        if tariff is None:
            raise UnknownTariff(f"tariff {tariff_code!r} is not on sale")
        order = Order(customer=customer, tariff=tariff, prompt=prompt)
        async with self._uow() as uow:
            await uow.orders.add(order)
            await uow.commit()
        return order

    async def get(self, order_id: UUID) -> Order:
        async with self._uow() as uow:
            return await self._load(uow, order_id)

    async def recent(self, limit: int = 20) -> list[Order]:
        async with self._uow() as uow:
            return await uow.orders.recent(limit)

    async def start_attempt(self, order_id: UUID) -> AttemptTicket:
        async with self._uow() as uow:
            order = await self._load(uow, order_id, for_update=True)
            order.ensure_ready_for_attempt()
            variants = await self._states.hydrate(self._tariffs.variants())
            decision = choose_variant(order, variants, self._clock.now())
            primary = decision.primary
            cost = primary.attempt_cost(order.tariff.spec)
            order.begin_attempt(primary.id, cost)
            await uow.orders.save(order)
            await uow.commit()
        return AttemptTicket(
            order_id=order.id,
            attempt_no=len(order.attempts),
            variant_id=primary.id,
            model=primary.model,
            cost=cost,
            fallbacks=tuple(v.id for v in decision.fallbacks),
            prompt=order.prompt,
            spec=order.tariff.spec,
        )

    async def report_result(
        self,
        order_id: UUID,
        outcome: Outcome,
        latency_ms: float | None = None,
        video_url: str | None = None,
        note: str | None = None,
    ) -> Order:
        async with self._uow() as uow:
            order = await self._load(uow, order_id, for_update=True)
            running = order.running_attempt()
            if outcome is Outcome.ERROR:
                order.abort_attempt(note=note)
            else:
                order.complete_attempt(
                    accepted=outcome is Outcome.ACCEPTED, video_url=video_url, note=note
                )
            await uow.orders.save(order)
            await uow.commit()
        if running is not None:
            await self._update_variant(running.variant_id, outcome, latency_ms)
        return order

    async def give_up(self, order_id: UUID) -> Order:
        async with self._uow() as uow:
            order = await self._load(uow, order_id, for_update=True)
            order.give_up()
            await uow.orders.save(order)
            await uow.commit()
        return order

    async def fail(self, order_id: UUID, note: str) -> Order:
        """Close an order broken by our own fault: abort the running attempt, then give up.

        Unlike report_result(ERROR) the variant's health is left alone: the model did nothing
        wrong. Idempotent: an already finished order is returned unchanged.
        """
        async with self._uow() as uow:
            order = await self._load(uow, order_id, for_update=True)
            if order.running_attempt() is not None:
                order.abort_attempt(note=note)
            if order.status is OrderStatus.IN_PROGRESS:
                order.give_up()
            await uow.orders.save(order)
            await uow.commit()
        return order

    async def _update_variant(
        self, variant_id: VariantId, outcome: Outcome, latency_ms: float | None
    ) -> None:
        template = self._tariffs.variant(variant_id)
        if template is None:  # dropped from the catalog since the attempt started
            return
        [variant] = await self._states.hydrate([template])
        if outcome is Outcome.ERROR:
            variant.record_error(self._clock.now())
        else:
            variant.record_generated(latency_ms if latency_ms is not None else variant.latency_ms)
            await self._states.record_review(variant_id, accepted=outcome is Outcome.ACCEPTED)
        await self._states.save_health(variant)

    @staticmethod
    async def _load(uow: UnitOfWork, order_id: UUID, *, for_update: bool = False) -> Order:
        order = await uow.orders.get(order_id, for_update=for_update)
        if order is None:
            raise OrderNotFound(f"order {order_id} not found")
        return order
