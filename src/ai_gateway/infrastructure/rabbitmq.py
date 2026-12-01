"""Order queue on RabbitMQ: the API enqueues an order id, workers run the production line.

Durable queue + persistent messages: orders survive a broker restart.
prefetch=4: one worker runs up to 4 orders concurrently (each is mostly waiting on I/O).
The message is acked after the handler returns, never requeued: a poison order must not
spin forever. Closing a crashed order is the handler's job (ProductionLine.run); here a
handler error is only logged.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractRobustChannel, AbstractRobustConnection

log = logging.getLogger(__name__)

QUEUE = "orders.production"
PREFETCH = 4


class RabbitOrderQueue:
    def __init__(self, url: str) -> None:
        self._url = url
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractRobustChannel | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self._url)
        channel = await self._connection.channel()
        await channel.set_qos(prefetch_count=PREFETCH)
        await channel.declare_queue(QUEUE, durable=True)
        self._channel = channel

    async def enqueue(self, order_id: UUID) -> None:
        channel = self._require_channel()
        await channel.default_exchange.publish(
            aio_pika.Message(
                str(order_id).encode(), delivery_mode=aio_pika.DeliveryMode.PERSISTENT
            ),
            routing_key=QUEUE,
        )

    async def consume(self, handler: Callable[[UUID], Awaitable[object]]) -> None:
        channel = self._require_channel()
        queue = await channel.declare_queue(QUEUE, durable=True)

        async def on_message(message: AbstractIncomingMessage) -> None:
            async with message.process(requeue=False, ignore_processed=True):
                order_id = UUID(message.body.decode())
                try:
                    await handler(order_id)
                except Exception:
                    log.exception("order %s: production failed", order_id)

        await queue.consume(on_message)

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()

    def _require_channel(self) -> AbstractRobustChannel:
        if self._channel is None:
            raise RuntimeError("RabbitOrderQueue.connect() was not called")
        return self._channel
