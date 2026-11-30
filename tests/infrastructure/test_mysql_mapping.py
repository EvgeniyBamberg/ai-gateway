"""Row mapping without a database: what goes in must come back identical."""

from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Order
from ai_gateway.infrastructure.mysql.mapping import (
    attempt_rows,
    order_from_rows,
    order_row,
    tariff_from_json,
    tariff_to_json,
)
from tests.application.world import TARIFF, VEO_LITE_720
from tests.domain.factories import PROMPT


def test_tariff_snapshot_roundtrip_keeps_price() -> None:
    restored = tariff_from_json(tariff_to_json(TARIFF))
    assert restored == TARIFF
    assert restored.price == Money.usd(24)


def test_order_roundtrip_with_attempts_in_order() -> None:
    order = Order(customer="agency-1", tariff=TARIFF, prompt=PROMPT)
    order.begin_attempt(VEO_LITE_720.id, Money.usd("0.40"))
    order.complete_attempt(accepted=False)
    order.begin_attempt(VEO_LITE_720.id, Money.usd("0.40"))

    rows = list(reversed(attempt_rows(order)))  # DB gives no order guarantee
    restored = order_from_rows(order_row(order), rows)
    assert restored == order
