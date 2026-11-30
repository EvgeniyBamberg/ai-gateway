"""Money value object. AI prices are tiny, so we keep micro-dollar precision and never use float."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

_PRECISION = Decimal("0.000001")


@dataclass(frozen=True, slots=True, order=True)
class Money:
    """Non-negative amount in USD. Immutable and compared by value."""

    amount: Decimal

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"Money cannot be negative: {self.amount}")
        object.__setattr__(self, "amount", self.amount.quantize(_PRECISION, ROUND_HALF_UP))

    @classmethod
    def usd(cls, value: str | int | Decimal) -> Money:
        return cls(Decimal(value))

    @classmethod
    def zero(cls) -> Money:
        return cls(Decimal(0))

    def __add__(self, other: Money) -> Money:
        return Money(self.amount + other.amount)

    def __sub__(self, other: Money) -> Money:
        return Money(self.amount - other.amount)

    def __mul__(self, factor: Decimal | int) -> Money:
        return Money(self.amount * factor)

    def ceil_to_dollar(self) -> Money:
        """Round up to a whole dollar. Prices round up only: rounding down eats the margin."""
        return Money(self.amount.to_integral_value(rounding=ROUND_CEILING))

    def __str__(self) -> str:
        """At least cents ($0.30, $12.00), more digits only when they matter ($0.000003)."""
        exponent = self.amount.normalize().as_tuple().exponent
        if isinstance(exponent, int) and exponent >= -2:
            return f"${self.amount:.2f}"
        return f"${self.amount.normalize():f}"
