import asyncio

import pytest
from redis.asyncio import Redis

from ai_gateway.infrastructure.redis_state import RedisVariantStateStore
from tests.application.world import VEO_LITE_720
from tests.domain.factories import NOW

pytestmark = pytest.mark.integration


async def test_unknown_variant_hydrates_with_defaults(redis: Redis) -> None:
    [v] = await RedisVariantStateStore(redis).hydrate([VEO_LITE_720])
    assert v.acceptance.attempts == 0
    assert v.breaker.opened_at is None
    assert v is not VEO_LITE_720


async def test_health_roundtrip_keeps_open_breaker(redis: Redis) -> None:
    store = RedisVariantStateStore(redis)
    [v] = await store.hydrate([VEO_LITE_720])
    for _ in range(3):
        v.record_error(NOW)
    await store.save_health(v)

    [again] = await store.hydrate([VEO_LITE_720])
    assert again.breaker.opened_at == NOW
    assert not again.is_available(NOW)


async def test_concurrent_reviews_lose_no_increments(redis: Redis) -> None:
    store = RedisVariantStateStore(redis)
    await asyncio.gather(
        *(store.record_review(VEO_LITE_720.id, accepted=i % 2 == 0) for i in range(50))
    )
    [v] = await store.hydrate([VEO_LITE_720])
    assert (v.acceptance.attempts, v.acceptance.accepted) == (50, 25)


async def test_save_health_does_not_overwrite_review_counters(redis: Redis) -> None:
    store = RedisVariantStateStore(redis)
    await store.record_review(VEO_LITE_720.id, accepted=True)
    [v] = await store.hydrate([VEO_LITE_720])
    v.record_generated(30_000)
    await store.save_health(v)

    [again] = await store.hydrate([VEO_LITE_720])
    assert again.acceptance.accepted == 1
