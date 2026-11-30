from datetime import timedelta

import pytest

from ai_gateway.domain.errors import NoVariantAvailable
from ai_gateway.domain.money import Money
from ai_gateway.domain.routing import choose_variant
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.domain.video import Resolution
from tests.domain.factories import NOW, order, rejected_n_times, tariff, variant

CHEAP, RELIABLE = "test/cheap", "test/reliable"


def setup() -> tuple[ModelVariant, ModelVariant]:
    """Tariff priced by RELIABLE ($0.50/attempt), CHEAP ($0.30/attempt) also allowed."""
    return variant(CHEAP, price="0.03"), variant(RELIABLE, price="0.05")


def pick(*variants: ModelVariant, ref: ModelVariant, extra: tuple[str, ...] = ()) -> str:
    o = order(tariff(ref, duration_s=10, extra_models=extra))
    return choose_variant(o, variants, NOW).primary.model


def test_without_history_cheaper_attempt_wins() -> None:
    cheap, reliable = setup()
    assert pick(cheap, reliable, ref=reliable, extra=(CHEAP,)) == CHEAP


def test_cheap_model_with_many_defects_loses_to_reliable_one() -> None:
    cheap, reliable = setup()
    rejected_n_times(cheap, attempts=20, accepted=0)  # 1/25 -> $7.50 per good clip
    rejected_n_times(reliable, attempts=10, accepted=8)  # 9/15 -> $0.83 per good clip
    assert pick(cheap, reliable, ref=reliable, extra=(CHEAP,)) == RELIABLE


def test_models_outside_the_tariff_are_ignored() -> None:
    cheap, reliable = setup()
    assert pick(cheap, reliable, ref=reliable) == RELIABLE


def test_variant_pricier_than_reference_is_never_used() -> None:
    cheap, reliable = setup()
    # tariff priced by CHEAP: RELIABLE would break the worst-case margin
    with pytest.raises(NoVariantAvailable):
        choose_variant(
            order(tariff(cheap, duration_s=10, extra_models=(RELIABLE,))), [reliable], NOW
        )


@pytest.mark.parametrize(
    "mismatch",
    [
        variant(CHEAP, resolution=Resolution.P1080, price="0.03"),
        variant(CHEAP, audio=False, price="0.03"),
        variant(CHEAP, max_duration_s=8, price="0.03"),
    ],
    ids=["resolution", "audio", "too-short"],
)
def test_variant_must_match_the_spec(mismatch: ModelVariant) -> None:
    _, reliable = setup()
    assert pick(mismatch, reliable, ref=reliable, extra=(CHEAP,)) == RELIABLE


def test_open_breaker_excludes_variant_until_cooldown() -> None:
    cheap, reliable = setup()
    for _ in range(3):
        cheap.record_error(NOW)
    o = order(tariff(reliable, duration_s=10, extra_models=(CHEAP,)))
    assert choose_variant(o, [cheap, reliable], NOW).primary.model == RELIABLE
    later = NOW + timedelta(minutes=5)
    assert choose_variant(o, [cheap, reliable], later).primary.model == CHEAP


def test_attempt_must_fit_remaining_cap() -> None:
    _, reliable = setup()
    o = order(tariff(reliable, duration_s=10))  # cap $7.50 = 15 x $0.50
    for _ in range(15):
        o.begin_attempt(reliable.id, Money.usd("0.50"))
        o.complete_attempt(accepted=False)
    with pytest.raises(NoVariantAvailable):
        choose_variant(o, [reliable], NOW)


def test_fallbacks_are_ranked_and_capped() -> None:
    ref = variant("test/d", price="0.09")
    others = [
        variant(f"test/{m}", price=p) for m, p in [("a", "0.03"), ("b", "0.05"), ("c", "0.07")]
    ]
    o = order(tariff(ref, duration_s=10, extra_models=("test/a", "test/b", "test/c")))
    decision = choose_variant(o, [ref, *others], NOW)
    assert decision.primary.model == "test/a"
    assert [v.model for v in decision.fallbacks] == ["test/b", "test/c"]


def test_equal_cost_prefers_faster_then_id() -> None:
    slow = variant("test/a", latency_ms=90_000)
    fast = variant("test/b", latency_ms=30_000)
    twin = variant("test/c", latency_ms=30_000)
    o = order(tariff(slow, duration_s=10, extra_models=("test/b", "test/c")))
    decision = choose_variant(o, [slow, twin, fast], NOW)
    assert [decision.primary.model, *(v.model for v in decision.fallbacks)] == [
        "test/b",
        "test/c",
        "test/a",
    ]
