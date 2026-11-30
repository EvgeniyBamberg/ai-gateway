"""Endpoints under /api. Each one is: parse -> one use-case call -> response model."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ai_gateway.api.container import Container
from ai_gateway.api.schemas import (
    AttemptResultIn,
    AttemptTicketOut,
    ConfigOut,
    CreateOrderIn,
    OrderOut,
    TariffOut,
)

router = APIRouter(prefix="/api")


def container(request: Request) -> Container:
    c: Container = request.app.state.container
    return c


Deps = Annotated[Container, Depends(container)]


@router.get("/health")
async def health(c: Deps) -> JSONResponse:
    report: dict[str, str] = {}
    for name, check in c.health_checks.items():
        try:
            await check()
            report[name] = "ok"
        except Exception as exc:  # health must report every failure, not crash on the first
            report[name] = f"fail: {type(exc).__name__}"
    healthy = all(v == "ok" for v in report.values())
    return JSONResponse(status_code=200 if healthy else 503, content=report)


@router.get("/config")
async def config(c: Deps) -> ConfigOut:
    return ConfigOut(mode=c.mode, auto_production=c.queue is not None)


@router.get("/tariffs")
async def list_tariffs(c: Deps) -> list[TariffOut]:
    return [TariffOut.of(t) for t in c.tariffs.tariffs()]


@router.post("/orders", status_code=201)
async def create_order(body: CreateOrderIn, c: Deps) -> OrderOut:
    order = await c.orders.create(body.customer, body.tariff_code, body.prompt)
    if c.queue is not None:
        await c.queue.enqueue(order.id)
    return OrderOut.of(order)


@router.get("/orders")
async def recent_orders(c: Deps, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[OrderOut]:
    return [OrderOut.of(o) for o in await c.orders.recent(limit)]


@router.get("/orders/{order_id}")
async def get_order(order_id: UUID, c: Deps) -> OrderOut:
    return OrderOut.of(await c.orders.get(order_id))


@router.post("/orders/{order_id}/attempts", status_code=201)
async def start_attempt(order_id: UUID, c: Deps) -> AttemptTicketOut:
    return AttemptTicketOut.of(await c.orders.start_attempt(order_id))


@router.post("/orders/{order_id}/attempts/current/result")
async def report_result(order_id: UUID, body: AttemptResultIn, c: Deps) -> OrderOut:
    order = await c.orders.report_result(
        order_id, body.outcome, body.latency_ms, video_url=body.video_url, note=body.note
    )
    return OrderOut.of(order)


@router.post("/orders/{order_id}/give-up")
async def give_up(order_id: UUID, c: Deps) -> OrderOut:
    return OrderOut.of(await c.orders.give_up(order_id))
