"""Production wiring: MySQL engine, Redis, OpenRouter catalog with background refresh."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator

import httpx
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from ai_gateway.api.container import Container
from ai_gateway.application.catalog_cache import CatalogCache
from ai_gateway.application.orders import OrderService
from ai_gateway.infrastructure.clock import SystemClock
from ai_gateway.infrastructure.mysql.uow import SqlUnitOfWork
from ai_gateway.infrastructure.openrouter.catalog_client import OpenRouterVideoCatalog
from ai_gateway.infrastructure.redis_state import RedisVariantStateStore
from ai_gateway.infrastructure.settings import Settings
from ai_gateway.infrastructure.tariff_config import load_tariff_definitions


@contextlib.asynccontextmanager
async def production_container() -> AsyncIterator[Container]:
    settings = Settings()
    engine = create_async_engine(settings.database_url, pool_size=10, pool_pre_ping=True)
    redis = Redis.from_url(settings.redis_url)
    async with httpx.AsyncClient() as http:
        catalog = CatalogCache(OpenRouterVideoCatalog(http), load_tariff_definitions())
        await catalog.refresh()  # fail fast: without a catalog nothing can be sold
        refresher = asyncio.create_task(_refresh_forever(catalog, settings.catalog_refresh_s))
        try:
            yield Container(
                orders=OrderService(
                    uow=lambda: SqlUnitOfWork(engine),
                    tariffs=catalog,
                    states=RedisVariantStateStore(redis),
                    clock=SystemClock(),
                ),
                tariffs=catalog,
                health_checks={
                    "mysql": lambda: _ping_mysql(engine),
                    "redis": lambda: _ping_redis(redis),
                },
            )
        finally:
            refresher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await refresher
            await redis.aclose()
            await engine.dispose()


async def _refresh_forever(catalog: CatalogCache, every_s: int) -> None:
    while True:
        await asyncio.sleep(every_s)
        await catalog.refresh_safely()


async def _ping_mysql(engine: AsyncEngine) -> None:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))


async def _ping_redis(redis: Redis) -> None:
    await redis.ping()
