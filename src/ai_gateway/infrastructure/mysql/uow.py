"""Unit of work and order repository over one MySQL connection/transaction."""

from __future__ import annotations

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncTransaction

from ai_gateway.domain.order import Order
from ai_gateway.infrastructure.mysql.mapping import attempt_rows, order_from_rows, order_row
from ai_gateway.infrastructure.mysql.tables import attempts, orders


class SqlOrderRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def add(self, order: Order) -> None:
        await self._conn.execute(orders.insert().values(order_row(order)))
        await self._upsert_attempts(order)

    async def get(self, order_id: UUID, *, for_update: bool = False) -> Order | None:
        query = select(orders).where(orders.c.id == str(order_id))
        if for_update:
            # Row lock until commit: a second request for the same order waits here
            # and then sees the attempt the first one started.
            query = query.with_for_update()
        row = (await self._conn.execute(query)).mappings().first()
        if row is None:
            return None
        found = await self._conn.execute(
            select(attempts).where(attempts.c.order_id == str(order_id))
        )
        return order_from_rows(dict(row), [dict(a) for a in found.mappings().all()])

    async def save(self, order: Order) -> None:
        await self._conn.execute(
            update(orders).where(orders.c.id == str(order.id)).values(status=order.status.value)
        )
        await self._upsert_attempts(order)

    async def _upsert_attempts(self, order: Order) -> None:
        rows = attempt_rows(order)
        if not rows:
            return
        stmt = insert(attempts).values(rows)
        # Attempts are append-only; after insert only the outcome fields change.
        await self._conn.execute(
            stmt.on_duplicate_key_update(
                status=stmt.inserted.status,
                video_url=stmt.inserted.video_url,
                note=stmt.inserted.note,
            )
        )

    async def recent(self, limit: int) -> list[Order]:
        rows = (
            (
                await self._conn.execute(
                    select(orders).order_by(orders.c.created_at.desc()).limit(limit)
                )
            )
            .mappings()
            .all()
        )
        if not rows:
            return []
        ids = [r["id"] for r in rows]
        found = await self._conn.execute(select(attempts).where(attempts.c.order_id.in_(ids)))
        by_order: dict[str, list[dict[str, object]]] = {i: [] for i in ids}
        for a in found.mappings().all():
            by_order[a["order_id"]].append(dict(a))
        return [order_from_rows(dict(r), by_order[r["id"]]) for r in rows]


class SqlUnitOfWork:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._conn: AsyncConnection | None = None
        self._tx: AsyncTransaction | None = None

    async def __aenter__(self) -> Self:
        self._conn = await self._engine.connect()
        self._tx = await self._conn.begin()
        self.orders = SqlOrderRepository(self._conn)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        assert self._conn is not None and self._tx is not None
        try:
            if self._tx.is_active:
                await self._tx.rollback()  # no commit() reached: nothing is kept
        finally:
            await self._conn.close()

    async def commit(self) -> None:
        assert self._tx is not None
        await self._tx.commit()
