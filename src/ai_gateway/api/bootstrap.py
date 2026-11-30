"""Production wiring: MySQL, Redis, RabbitMQ, OpenRouter catalog, generation adapters."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

import httpx
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from ai_gateway.api.container import Container
from ai_gateway.application.catalog_cache import CatalogCache
from ai_gateway.application.orders import OrderService
from ai_gateway.application.ports import DefectChecker, VideoGenerator
from ai_gateway.application.production import ProductionLine
from ai_gateway.infrastructure.clock import SystemClock
from ai_gateway.infrastructure.mysql.uow import SqlUnitOfWork
from ai_gateway.infrastructure.openrouter.catalog_client import OpenRouterVideoCatalog
from ai_gateway.infrastructure.rabbitmq import RabbitOrderQueue
from ai_gateway.infrastructure.redis_state import RedisVariantStateStore
from ai_gateway.infrastructure.settings import Settings
from ai_gateway.infrastructure.simulation import SimulatedChecker, SimulatedGenerator
from ai_gateway.infrastructure.tariff_config import load_tariff_definitions

log = logging.getLogger(__name__)


@contextlib.asynccontextmanager
async def production_container() -> AsyncIterator[Container]:
    settings = Settings()
    engine = create_async_engine(settings.database_url, pool_size=10, pool_pre_ping=True)
    redis = Redis.from_url(settings.redis_url)
    queue = RabbitOrderQueue(settings.rabbitmq_url)
    await queue.connect()
    async with httpx.AsyncClient() as http:
        catalog = CatalogCache(OpenRouterVideoCatalog(http), load_tariff_definitions())
        await catalog.refresh()  # fail fast: without a catalog nothing can be sold
        refresher = asyncio.create_task(_refresh_forever(catalog, settings.catalog_refresh_s))
        orders = OrderService(
            uow=lambda: SqlUnitOfWork(engine),
            tariffs=catalog,
            states=RedisVariantStateStore(redis),
            clock=SystemClock(),
        )
        if settings.run_worker:
            generator, checker = _generation_adapters(settings)
            await queue.consume(ProductionLine(orders, generator, checker).run)
            log.info("worker consuming orders, mode=%s", settings.mode)
        try:
            yield Container(
                orders=orders,
                tariffs=catalog,
                queue=queue,
                mode=settings.mode,
                health_checks={
                    "mysql": lambda: _ping_mysql(engine),
                    "redis": lambda: _ping_redis(redis),
                },
            )
        finally:
            refresher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await refresher
            await queue.close()
            await redis.aclose()
            await engine.dispose()


def _generation_adapters(settings: Settings) -> tuple[VideoGenerator, DefectChecker]:
    if settings.mode == "simulation":
        return SimulatedGenerator(settings.media_dir), SimulatedChecker()
    raise NotImplementedError("live mode: OpenRouter generation is the next step")


async def _refresh_forever(catalog: CatalogCache, every_s: int) -> None:
    while True:
        await asyncio.sleep(every_s)
        await catalog.refresh_safely()


async def _ping_mysql(engine: AsyncEngine) -> None:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))


async def _ping_redis(redis: Redis) -> None:
    await redis.ping()
