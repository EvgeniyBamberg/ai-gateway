"""Circuit breaker: stop sending traffic to a provider that keeps failing, then probe it again.

State is derived from data + current time instead of being mutated on read,
so `state_at()` is a pure query and the breaker is trivial to test with a fake clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class BreakerState(StrEnum):
    CLOSED = "closed"  # healthy, traffic flows
    OPEN = "open"  # failing, traffic blocked until cooldown passes
    HALF_OPEN = "half_open"  # cooldown passed, next request is a probe


@dataclass(slots=True)
class CircuitBreaker:
    failure_threshold: int = 3
    cooldown: timedelta = timedelta(seconds=30)
    consecutive_failures: int = 0
    opened_at: datetime | None = None

    def state_at(self, now: datetime) -> BreakerState:
        if self.opened_at is None:
            return BreakerState.CLOSED
        if now - self.opened_at < self.cooldown:
            return BreakerState.OPEN
        return BreakerState.HALF_OPEN

    def allows_request(self, now: datetime) -> bool:
        return self.state_at(now) is not BreakerState.OPEN

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.opened_at = None

    def record_failure(self, now: datetime) -> None:
        probe_failed = self.state_at(now) is BreakerState.HALF_OPEN
        self.consecutive_failures += 1
        if probe_failed or self.consecutive_failures >= self.failure_threshold:
            self.opened_at = now
