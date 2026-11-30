from decimal import Decimal

from ai_gateway.domain.acceptance import AcceptanceStats


def test_without_data_assumes_one_good_clip_in_five() -> None:
    assert AcceptanceStats().rate() == Decimal("0.2")


def test_real_results_shift_the_rate() -> None:
    stats = AcceptanceStats()
    for accepted in [True] * 8 + [False] * 2:
        stats.record(accepted)
    assert stats.rate() == Decimal(9) / Decimal(15)


def test_rate_never_hits_zero_so_cost_stays_finite() -> None:
    stats = AcceptanceStats()
    for _ in range(100):
        stats.record(accepted=False)
    assert stats.rate() > 0
