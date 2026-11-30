from decimal import Decimal

import pytest

from ai_gateway.domain.money import Money
from ai_gateway.domain.tariff import PricingPolicy, QualityClass, Tariff
from ai_gateway.domain.video import Resolution, VideoSpec
from tests.domain.factories import GROK_LITE, VEO, VEO_FAST, VEO_LITE, tariff, variant

# The agreed price table: price = attempt cost x 15 (worst case) x 2, rounded up to a dollar.
PRICE_TABLE = [
    # model, resolution, $/s, duration, attempt cost, worst case, price
    (GROK_LITE, Resolution.P720, "0.03", 10, "0.30", "4.50", 9),
    (VEO_FAST, Resolution.P720, "0.10", 8, "0.80", "12.00", 24),
    (VEO_LITE, Resolution.P1080, "0.08", 8, "0.64", "9.60", 20),
    (VEO_FAST, Resolution.P1080, "0.12", 8, "0.96", "14.40", 29),
    (VEO_FAST, Resolution.P4K, "0.30", 8, "2.40", "36.00", 72),
    (VEO, Resolution.P4K, "0.60", 8, "4.80", "72.00", 144),
]


@pytest.mark.parametrize(
    ("model", "resolution", "per_second", "duration", "attempt", "worst", "price"),
    PRICE_TABLE,
    ids=lambda v: str(v),
)
def test_agreed_price_table(
    model: str,
    resolution: Resolution,
    per_second: str,
    duration: int,
    attempt: str,
    worst: str,
    price: int,
) -> None:
    ref = variant(model, resolution, per_second, max_duration_s=duration)
    t = tariff(ref, duration_s=duration)
    assert t.reference_attempt_cost == Money.usd(attempt)
    assert t.spending_cap == Money.usd(worst)
    assert t.price == Money.usd(price)


@pytest.mark.parametrize("row", PRICE_TABLE, ids=lambda r: f"{r[0]}-{r[1]}")
def test_worst_case_still_keeps_at_least_100_percent_markup(row: tuple[object, ...]) -> None:
    worst, price = Money.usd(str(row[5])), Money.usd(int(str(row[6])))
    assert price.amount >= worst.amount * 2


def test_price_rounds_up_never_down() -> None:
    # 9.60 x 2 = 19.20: rounding down to 19 would break the 100% markup promise
    assert PricingPolicy().price_for(Money.usd("0.64")) == Money.usd(20)


def test_policy_coefficients_are_configurable() -> None:
    policy = PricingPolicy(worst_case_attempts=10, markup=Decimal(3))
    assert policy.price_for(Money.usd("0.30")) == Money.usd(9)


def test_tariff_allows_reference_and_extra_models() -> None:
    t = tariff(variant(VEO_LITE), extra_models=(GROK_LITE,))
    assert t.models == {VEO_LITE, GROK_LITE}


def test_reference_must_be_able_to_render_the_spec() -> None:
    veo_8s = variant(VEO_FAST, max_duration_s=8)
    with pytest.raises(ValueError, match="cannot render"):
        Tariff.priced_by(
            code="720p-10s",
            quality=QualityClass.PREMIUM,
            spec=VideoSpec(Resolution.P720, duration_s=10),
            reference=veo_8s,
        )


def test_video_duration_must_be_positive() -> None:
    with pytest.raises(ValueError):
        VideoSpec(Resolution.P720, duration_s=0)
