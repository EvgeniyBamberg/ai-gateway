"""Routing domain service: pick the variant with the cheapest *accepted* clip for an order.

Ranking key is expected cost per accepted clip (attempt cost / acceptance rate), so a cheap
model that produces mostly defects loses to a pricier reliable one. Ties go to the faster
variant, then to the id, to keep routing deterministic.

A variant may never cost more per attempt than the tariff's reference model: the tariff
price was computed from that cost, and a pricier variant would break the worst-case margin.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from ai_gateway.domain.errors import NoVariantAvailable
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Order
from ai_gateway.domain.tariff import Tariff
from ai_gateway.domain.variant import ModelVariant


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    primary: ModelVariant
    fallbacks: tuple[ModelVariant, ...]


def choose_variant(
    order: Order,
    variants: Iterable[ModelVariant],
    now: datetime,
    max_fallbacks: int = 2,
) -> RoutingDecision:
    tariff, cap = order.tariff, order.remaining_cap()
    candidates = [v for v in variants if _is_eligible(v, tariff, cap, now)]
    if not candidates:
        raise NoVariantAvailable(f"order {order.id}: no variant for tariff {tariff.code}")

    candidates.sort(
        key=lambda v: (v.expected_cost_per_accepted(tariff.spec), v.latency_ms, v.id.value)
    )
    primary, *rest = candidates
    return RoutingDecision(primary=primary, fallbacks=tuple(rest[:max_fallbacks]))


def _is_eligible(variant: ModelVariant, tariff: Tariff, cap: Money, now: datetime) -> bool:
    if variant.model not in tariff.models or not variant.can_render(tariff.spec):
        return False
    if not variant.is_available(now):
        return False
    cost = variant.attempt_cost(tariff.spec)
    return cost <= tariff.reference_attempt_cost and cost <= cap
