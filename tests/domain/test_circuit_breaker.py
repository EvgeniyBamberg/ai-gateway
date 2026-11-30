from datetime import timedelta

from ai_gateway.domain.circuit_breaker import BreakerState, CircuitBreaker
from tests.domain.factories import NOW


def failing_breaker(times: int) -> CircuitBreaker:
    breaker = CircuitBreaker(failure_threshold=3, cooldown=timedelta(seconds=30))
    for _ in range(times):
        breaker.record_failure(NOW)
    return breaker


def test_stays_closed_below_threshold() -> None:
    assert failing_breaker(2).state_at(NOW) is BreakerState.CLOSED


def test_opens_at_threshold_and_blocks_traffic() -> None:
    breaker = failing_breaker(3)
    assert breaker.state_at(NOW) is BreakerState.OPEN
    assert not breaker.allows_request(NOW + timedelta(seconds=29))


def test_half_opens_after_cooldown_to_let_a_probe_through() -> None:
    breaker = failing_breaker(3)
    later = NOW + timedelta(seconds=30)
    assert breaker.state_at(later) is BreakerState.HALF_OPEN
    assert breaker.allows_request(later)


def test_failed_probe_reopens_immediately() -> None:
    breaker = failing_breaker(3)
    later = NOW + timedelta(seconds=31)
    breaker.record_failure(later)
    assert breaker.state_at(later) is BreakerState.OPEN


def test_success_resets_everything() -> None:
    breaker = failing_breaker(3)
    breaker.record_success()
    assert breaker.state_at(NOW) is BreakerState.CLOSED
    assert breaker.consecutive_failures == 0


def test_reading_state_does_not_mutate_breaker() -> None:
    breaker = failing_breaker(3)
    breaker.state_at(NOW + timedelta(hours=1))
    assert breaker.state_at(NOW) is BreakerState.OPEN
