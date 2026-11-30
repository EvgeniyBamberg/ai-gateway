import pytest

from ai_gateway.domain.errors import BudgetExceeded
from ai_gateway.domain.money import Money
from tests.domain.factories import budget


def test_charge_reduces_remaining() -> None:
    b = budget("10")
    b.charge(Money.usd("3.5"))
    assert b.remaining() == Money.usd("6.5")


def test_can_spend_exactly_the_remaining_amount() -> None:
    b = budget("10")
    b.charge(Money.usd("10"))
    assert b.remaining() == Money.zero()


def test_overspend_is_rejected_and_nothing_is_charged() -> None:
    b = budget("10")
    with pytest.raises(BudgetExceeded):
        b.charge(Money.usd("10.01"))
    assert b.spent == Money.zero()


def test_remaining_never_goes_negative_if_limit_is_lowered() -> None:
    b = budget("10")
    b.charge(Money.usd("8"))
    b.limit = Money.usd("5")
    assert b.remaining() == Money.zero()
