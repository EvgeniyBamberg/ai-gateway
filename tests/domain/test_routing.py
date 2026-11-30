from datetime import timedelta

import pytest

from ai_gateway.domain.errors import NoProviderAvailable
from ai_gateway.domain.provider import Modality
from ai_gateway.domain.request import Strategy
from ai_gateway.domain.routing import choose_providers
from tests.domain.factories import NOW, budget, provider, request

CHEAP_SLOW = provider("cheap", price="0.001", latency_ms=3000)
PRICEY_FAST = provider("fast", price="0.05", latency_ms=200)
MIDDLE = provider("middle", price="0.01", latency_ms=800)
ALL = [CHEAP_SLOW, PRICEY_FAST, MIDDLE]


def primary_id(strategy: Strategy) -> str:
    decision = choose_providers(request(strategy=strategy), ALL, budget(), NOW)
    return decision.primary.id.value


def test_cheapest_strategy_picks_lowest_cost() -> None:
    assert primary_id(Strategy.CHEAPEST) == "cheap"


def test_fastest_strategy_picks_lowest_latency() -> None:
    assert primary_id(Strategy.FASTEST) == "fast"


def test_balanced_strategy_avoids_both_extremes() -> None:
    assert primary_id(Strategy.BALANCED) == "middle"


def test_fallbacks_follow_ranking_and_exclude_primary() -> None:
    decision = choose_providers(request(strategy=Strategy.CHEAPEST), ALL, budget(), NOW)
    assert [p.id.value for p in decision.fallbacks] == ["middle", "fast"]


def test_fallback_count_is_capped() -> None:
    decision = choose_providers(request(), ALL, budget(), NOW, max_fallbacks=1)
    assert len(decision.fallbacks) == 1


def test_skips_providers_of_other_modality() -> None:
    video = provider("veo", price="0.0001", modality=Modality.VIDEO)
    decision = choose_providers(request(strategy=Strategy.CHEAPEST), [video, MIDDLE], budget(), NOW)
    assert decision.primary.id.value == "middle"


def test_skips_provider_with_open_breaker() -> None:
    broken = provider("broken", price="0.0001")
    for _ in range(3):
        broken.record_failure(NOW)
    decision = choose_providers(
        request(strategy=Strategy.CHEAPEST), [broken, MIDDLE], budget(), NOW
    )
    assert decision.primary.id.value == "middle"


def test_broken_provider_returns_after_cooldown() -> None:
    broken = provider("broken", price="0.0001")
    for _ in range(3):
        broken.record_failure(NOW)
    later = NOW + timedelta(minutes=5)
    decision = choose_providers(
        request(strategy=Strategy.CHEAPEST), [broken, MIDDLE], budget(), later
    )
    assert decision.primary.id.value == "broken"


def test_respects_latency_limit() -> None:
    decision = choose_providers(
        request(strategy=Strategy.CHEAPEST, max_latency_ms=1000), ALL, budget(), NOW
    )
    assert decision.primary.id.value == "middle"


def test_skips_providers_the_budget_cannot_afford() -> None:
    decision = choose_providers(
        request(units="100", strategy=Strategy.FASTEST), ALL, budget("2"), NOW
    )
    assert decision.primary.id.value == "middle"


def test_estimated_cost_uses_primary_price() -> None:
    decision = choose_providers(request(units="10", strategy=Strategy.CHEAPEST), ALL, budget(), NOW)
    assert str(decision.estimated_cost) == "$0.01"


def test_raises_when_nothing_is_eligible() -> None:
    with pytest.raises(NoProviderAvailable):
        choose_providers(request(modality=Modality.IMAGE), ALL, budget(), NOW)


def test_equal_scores_break_ties_by_id_for_determinism() -> None:
    twins = [provider("b"), provider("a")]
    decision = choose_providers(request(), twins, budget(), NOW)
    assert decision.primary.id.value == "a"
