"""Tariff: what the customer buys and for how much. Price = worst case x markup, rounded up.

Worst case = 15 attempts on the reference model. Markup x2 keeps a 100% markup even then.
The price is derived from the reference model's current price, never typed in by hand,
so a provider price change re-prices the tariff the next time the catalog is synced.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from ai_gateway.domain.money import Money
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.domain.video import VideoSpec


class QualityClass(StrEnum):
    ECONOMY = "economy"
    PREMIUM = "premium"


@dataclass(frozen=True, slots=True)
class PricingPolicy:
    worst_case_attempts: int = 15
    markup: Decimal = Decimal(2)

    def worst_case_cost(self, attempt_cost: Money) -> Money:
        return attempt_cost * self.worst_case_attempts

    def price_for(self, attempt_cost: Money) -> Money:
        return (self.worst_case_cost(attempt_cost) * self.markup).ceil_to_dollar()


@dataclass(frozen=True, slots=True)
class Tariff:
    code: str
    quality: QualityClass
    spec: VideoSpec
    reference_model: str
    models: frozenset[str]
    reference_attempt_cost: Money
    policy: PricingPolicy = field(default_factory=PricingPolicy)

    @classmethod
    def priced_by(
        cls,
        code: str,
        quality: QualityClass,
        spec: VideoSpec,
        reference: ModelVariant,
        extra_models: Iterable[str] = (),
        policy: PricingPolicy | None = None,
    ) -> Tariff:
        if not reference.can_render(spec):
            raise ValueError(f"{reference.id.value} cannot render {spec}")
        return cls(
            code=code,
            quality=quality,
            spec=spec,
            reference_model=reference.model,
            models=frozenset({reference.model, *extra_models}),
            reference_attempt_cost=reference.attempt_cost(spec),
            policy=policy or PricingPolicy(),
        )

    @property
    def price(self) -> Money:
        return self.policy.price_for(self.reference_attempt_cost)

    @property
    def spending_cap(self) -> Money:
        """Most we may spend on one order. Above it the order fails and the customer pays 0."""
        return self.policy.worst_case_cost(self.reference_attempt_cost)
