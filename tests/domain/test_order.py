import pytest

from ai_gateway.domain.errors import InvalidOrderState, SpendingCapReached
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import AttemptStatus, Order, OrderStatus
from tests.domain.factories import VEO_FAST, order, tariff, variant

# 720p premium: $0.80 per attempt, cap $12.00 (15 attempts), price $24
VEO_720 = variant(VEO_FAST, price="0.10", max_duration_s=8)
ATTEMPT = Money.usd("0.80")


def fresh() -> Order:
    return order(tariff(VEO_720))


def test_accepted_clip_is_billed_at_tariff_price() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.complete_attempt(accepted=True)
    assert o.status is OrderStatus.ACCEPTED
    assert o.amount_due() == Money.usd(24)


def test_rejected_attempt_costs_us_but_order_continues() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.complete_attempt(accepted=False)
    assert o.status is OrderStatus.IN_PROGRESS
    assert o.spent() == ATTEMPT
    assert o.amount_due() == Money.zero()


def test_running_attempt_reserves_its_cost() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    assert o.remaining_cap() == Money.usd("11.20")


def test_provider_error_is_not_billed() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.abort_attempt()
    assert o.attempts[0].status is AttemptStatus.ERRORED
    assert o.spent() == Money.zero()


def test_worst_case_fits_cap_exactly_and_one_more_attempt_is_refused() -> None:
    o = fresh()
    for _ in range(15):
        o.begin_attempt(VEO_720.id, ATTEMPT)
        o.complete_attempt(accepted=False)
    assert o.spent() == Money.usd(12)
    with pytest.raises(SpendingCapReached):
        o.begin_attempt(VEO_720.id, ATTEMPT)


def test_failed_order_costs_customer_nothing() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.complete_attempt(accepted=False)
    o.give_up()
    assert o.status is OrderStatus.FAILED
    assert o.amount_due() == Money.zero()


def test_only_one_attempt_at_a_time() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    with pytest.raises(InvalidOrderState, match="already running"):
        o.begin_attempt(VEO_720.id, ATTEMPT)


def test_cannot_give_up_while_attempt_is_running() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    with pytest.raises(InvalidOrderState):
        o.give_up()


def test_no_new_attempts_after_acceptance() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.complete_attempt(accepted=True)
    with pytest.raises(InvalidOrderState):
        o.begin_attempt(VEO_720.id, ATTEMPT)


def test_attempt_keeps_video_and_review_note() -> None:
    o = fresh()
    o.begin_attempt(VEO_720.id, ATTEMPT)
    o.complete_attempt(accepted=False, video_url="/media/a.mp4", note="деформированы руки")
    assert (o.attempts[0].video_url, o.attempts[0].note) == ("/media/a.mp4", "деформированы руки")
    assert o.accepted_attempt() is None


def test_empty_or_huge_prompt_is_rejected() -> None:
    t = tariff(VEO_720)
    with pytest.raises(ValueError, match="empty"):
        Order(customer="a", tariff=t, prompt="   ")
    with pytest.raises(ValueError, match="longer"):
        Order(customer="a", tariff=t, prompt="x" * 2001)


def test_completing_without_running_attempt_is_an_error() -> None:
    with pytest.raises(InvalidOrderState, match="no running attempt"):
        fresh().complete_attempt(accepted=True)
