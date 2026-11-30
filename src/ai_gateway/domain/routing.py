"""Routing domain service: pick the primary provider and ordered fallbacks for a request.

Score = w_cost * normalized_cost + w_latency * normalized_latency (lower is better).
Normalization is min-max across eligible candidates, so weights mean the same thing
whether prices are $0.001 or $5. Ties break by provider id to keep routing deterministic.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ai_gateway.domain.budget import Budget
from ai_gateway.domain.errors import NoProviderAvailable
from ai_gateway.domain.money import Money
from ai_gateway.domain.provider import Provider
from ai_gateway.domain.request import GenerationRequest, Strategy

_WEIGHTS: dict[Strategy, tuple[float, float]] = {
    Strategy.CHEAPEST: (1.0, 0.0),
    Strategy.FASTEST: (0.0, 1.0),
    Strategy.BALANCED: (0.5, 0.5),
}


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    request_id: UUID
    primary: Provider
    fallbacks: tuple[Provider, ...]
    estimated_cost: Money


def choose_providers(
    request: GenerationRequest,
    providers: Iterable[Provider],
    budget: Budget,
    now: datetime,
    max_fallbacks: int = 2,
) -> RoutingDecision:
    candidates = [p for p in providers if _is_eligible(p, request, budget, now)]
    if not candidates:
        raise NoProviderAvailable(f"no provider for {request.modality} request {request.id}")

    primary, *rest = _rank(candidates, request)
    return RoutingDecision(
        request_id=request.id,
        primary=primary,
        fallbacks=tuple(rest[:max_fallbacks]),
        estimated_cost=primary.cost_for(request.units),
    )


def _is_eligible(
    provider: Provider, request: GenerationRequest, budget: Budget, now: datetime
) -> bool:
    if provider.modality is not request.modality or not provider.is_available(now):
        return False
    if request.max_latency_ms is not None and provider.latency_ms > request.max_latency_ms:
        return False
    return budget.can_afford(provider.cost_for(request.units))


def _rank(candidates: Sequence[Provider], request: GenerationRequest) -> list[Provider]:
    w_cost, w_latency = _WEIGHTS[request.strategy]
    costs = [float(p.cost_for(request.units).amount) for p in candidates]
    latencies = [p.latency_ms for p in candidates]
    norm_costs = _normalize(costs)
    norm_latencies = _normalize(latencies)

    scored = [
        (w_cost * c + w_latency * lat, p.id.value, p)
        for p, c, lat in zip(candidates, norm_costs, norm_latencies, strict=True)
    ]
    scored.sort(key=lambda item: (item[0], item[1]))
    return [p for _, _, p in scored]


def _normalize(values: Sequence[float]) -> list[float]:
    low, high = min(values), max(values)
    if high == low:
        return [0.0] * len(values)
    return [(v - low) / (high - low) for v in values]
