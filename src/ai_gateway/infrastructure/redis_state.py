"""Live variant state in Redis: one hash per variant, shared by all API workers.

Acceptance counters use HINCRBY (atomic). Health (breaker, latency) is read-modify-write:
two workers failing on the same variant at the same moment may lose one failure count.
Acceptable for a breaker with threshold 3; documented instead of over-engineered.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from datetime import datetime

from redis.asyncio import Redis

from ai_gateway.domain.acceptance import AcceptanceStats
from ai_gateway.domain.circuit_breaker import CircuitBreaker
from ai_gateway.domain.variant import ModelVariant, VariantId

_PREFIX = "variant:"


def _key(variant_id: VariantId) -> str:
    return f"{_PREFIX}{variant_id.value}"


class RedisVariantStateStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def hydrate(self, templates: Sequence[ModelVariant]) -> list[ModelVariant]:
        async with self._redis.pipeline(transaction=False) as pipe:
            for t in templates:
                pipe.hgetall(_key(t.id))
            states: list[dict[bytes, bytes]] = await pipe.execute()
        return [_with_state(t, s) for t, s in zip(templates, states, strict=True)]

    async def save_health(self, variant: ModelVariant) -> None:
        opened = variant.breaker.opened_at
        await self._redis.hset(
            _key(variant.id),
            mapping={
                "failures": variant.breaker.consecutive_failures,
                "opened_at": opened.isoformat() if opened else "",
                "latency_ms": variant.latency_ms,
            },
        )

    async def record_review(self, variant_id: VariantId, accepted: bool) -> None:
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.hincrby(_key(variant_id), "attempts", 1)
            if accepted:
                pipe.hincrby(_key(variant_id), "accepted", 1)
            await pipe.execute()


def _with_state(template: ModelVariant, raw: dict[bytes, bytes]) -> ModelVariant:
    s = {k.decode(): v.decode() for k, v in raw.items()}
    opened = s.get("opened_at")
    return dataclasses.replace(
        template,
        latency_ms=float(s.get("latency_ms", template.latency_ms)),
        breaker=CircuitBreaker(
            failure_threshold=template.breaker.failure_threshold,
            cooldown=template.breaker.cooldown,
            consecutive_failures=int(s.get("failures", 0)),
            opened_at=datetime.fromisoformat(opened) if opened else None,
        ),
        acceptance=AcceptanceStats(
            attempts=int(s.get("attempts", 0)), accepted=int(s.get("accepted", 0))
        ),
    )
