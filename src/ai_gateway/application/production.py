"""Production line: drive one order from the first attempt to an accepted clip or a failure.

attempt -> generate -> defect check -> report, repeated until:
  - a clip is accepted (customer pays the tariff price), or
  - no variant fits the remaining cap / all are broken (order fails, customer pays nothing).

Each step goes through OrderService, so the same locking and money rules apply as for
manual calls over HTTP. A redelivered queue message for a finished order is a no-op.
An unexpected crash closes the order as failed (customer pays nothing) instead of leaving it
hanging. If even that fails (database down), the error propagates to the queue and is logged.
"""

from __future__ import annotations

import logging
from uuid import UUID

from ai_gateway.application.errors import GenerationFailed
from ai_gateway.application.orders import AttemptTicket, OrderService, Outcome
from ai_gateway.application.ports import DefectChecker, VideoGenerator
from ai_gateway.domain.errors import InvalidOrderState, NoVariantAvailable, SpendingCapReached
from ai_gateway.domain.order import Order, OrderStatus

log = logging.getLogger(__name__)

# Safety net against an endless loop if something keeps erroring for free.
MAX_ATTEMPTS = 40


class ProductionLine:
    def __init__(
        self, orders: OrderService, generator: VideoGenerator, checker: DefectChecker
    ) -> None:
        self._orders = orders
        self._generator = generator
        self._checker = checker

    async def run(self, order_id: UUID) -> Order:
        try:
            return await self._drive(order_id)
        except Exception as exc:
            # Our bug or an unexpected adapter failure. Without this the queue message is
            # acked and the order hangs "in progress" forever with the customer waiting.
            log.exception("order %s: production crashed, closing it as failed", order_id)
            return await self._orders.fail(
                order_id, note=f"внутренняя ошибка: {type(exc).__name__}"
            )

    async def _drive(self, order_id: UUID) -> Order:
        for _ in range(MAX_ATTEMPTS):
            try:
                ticket = await self._orders.start_attempt(order_id)
            except (NoVariantAvailable, SpendingCapReached) as exc:
                log.info("order %s: giving up: %s", order_id, exc)
                return await self._orders.give_up(order_id)
            except InvalidOrderState:
                return await self._orders.get(order_id)  # already finished or in progress elsewhere

            order = await self._attempt(ticket)
            if order.status is not OrderStatus.IN_PROGRESS:
                return order
        log.warning("order %s: hit MAX_ATTEMPTS, giving up", order_id)
        return await self._orders.give_up(order_id)

    async def _attempt(self, ticket: AttemptTicket) -> Order:
        try:
            clip = await self._generator.generate(ticket.model, ticket.prompt, ticket.spec)
        except GenerationFailed as exc:
            return await self._orders.report_result(ticket.order_id, Outcome.ERROR, note=str(exc))

        review = await self._checker.review(clip, ticket.prompt)
        return await self._orders.report_result(
            ticket.order_id,
            Outcome.ACCEPTED if review.accepted else Outcome.REJECTED,
            latency_ms=clip.latency_ms,
            video_url=clip.url,
            note=review.note,
        )
