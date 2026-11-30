"""Real MySQL (gateway_test database) and Redis (db 15) from docker compose.

Run: docker compose up -d --wait; uv run pytest -m integration
"""

from collections.abc import AsyncIterator

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from ai_gateway.application.orders import OrderService
from ai_gateway.infrastructure.mysql.tables import metadata
from ai_gateway.infrastructure.mysql.uow import SqlUnitOfWork
from ai_gateway.infrastructure.redis_state import RedisVariantStateStore
from tests.application.fakes import FixedClock, StaticTariffBook
from tests.application.world import TARIFF, VEO_FAST_720, VEO_LITE_720
from tests.domain.factories import NOW

TEST_DB_URL = "mysql+aiomysql://gateway:gateway-dev@127.0.0.1:3306/gateway_test"
TEST_REDIS_URL = "redis://127.0.0.1:6379/15"


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(TEST_DB_URL, pool_size=5)
    async with eng.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def redis() -> AsyncIterator[Redis]:
    client = Redis.from_url(TEST_REDIS_URL)
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.aclose()


@pytest.fixture
def service(engine: AsyncEngine, redis: Redis) -> OrderService:
    return OrderService(
        uow=lambda: SqlUnitOfWork(engine),
        tariffs=StaticTariffBook([TARIFF], [VEO_FAST_720, VEO_LITE_720]),
        states=RedisVariantStateStore(redis),
        clock=FixedClock(NOW),
    )
