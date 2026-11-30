from decimal import Decimal

import pytest

from ai_gateway.domain.money import Money


def test_rejects_negative_amount() -> None:
    with pytest.raises(ValueError, match="negative"):
        Money.usd("-0.01")


def test_keeps_micro_dollar_precision_without_float_errors() -> None:
    price = Money.usd("0.000003")
    assert price * 1000 == Money.usd("0.003")


def test_rounds_beyond_micro_dollars() -> None:
    assert Money(Decimal("0.0000015")) == Money.usd("0.000002")


def test_subtraction_below_zero_is_an_error() -> None:
    with pytest.raises(ValueError):
        Money.usd(1) - Money.usd(2)


def test_ceil_to_dollar_rounds_any_cent_up() -> None:
    assert Money.usd("19.000001").ceil_to_dollar() == Money.usd(20)
    assert Money.usd("19").ceil_to_dollar() == Money.usd(19)


def test_prints_cents_and_keeps_tiny_prices_readable() -> None:
    assert str(Money.usd("0.3")) == "$0.30"
    assert str(Money.usd(12)) == "$12.00"
    assert str(Money.usd("0.000003")) == "$0.000003"


def test_values_are_ordered() -> None:
    assert Money.usd("0.5") < Money.usd(1)
