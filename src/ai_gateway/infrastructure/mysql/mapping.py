"""Domain <-> rows. Kept apart from SQL so both stay small and testable without a database."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any
from uuid import UUID

from ai_gateway.domain.money import Money
from ai_gateway.domain.order import Attempt, AttemptStatus, Order, OrderStatus
from ai_gateway.domain.tariff import PricingPolicy, QualityClass, Tariff
from ai_gateway.domain.variant import VariantId
from ai_gateway.domain.video import Resolution, VideoSpec


def tariff_to_json(t: Tariff) -> dict[str, Any]:
    return {
        "code": t.code,
        "quality": t.quality.value,
        "resolution": t.spec.resolution.value,
        "duration_s": t.spec.duration_s,
        "audio": t.spec.audio,
        "reference_model": t.reference_model,
        "models": sorted(t.models),
        "reference_attempt_cost": str(t.reference_attempt_cost.amount),
        "worst_case_attempts": t.policy.worst_case_attempts,
        "markup": str(t.policy.markup),
    }


def tariff_from_json(d: Mapping[str, Any]) -> Tariff:
    return Tariff(
        code=d["code"],
        quality=QualityClass(d["quality"]),
        spec=VideoSpec(Resolution(d["resolution"]), int(d["duration_s"]), bool(d["audio"])),
        reference_model=d["reference_model"],
        models=frozenset(d["models"]),
        reference_attempt_cost=Money(Decimal(d["reference_attempt_cost"])),
        policy=PricingPolicy(int(d["worst_case_attempts"]), Decimal(d["markup"])),
    )


def order_row(order: Order) -> dict[str, Any]:
    return {
        "id": str(order.id),
        "customer": order.customer,
        "tariff_code": order.tariff.code,
        "prompt": order.prompt,
        "tariff": tariff_to_json(order.tariff),
        "price": order.tariff.price.amount,
        "spending_cap": order.tariff.spending_cap.amount,
        "status": order.status.value,
    }


def attempt_rows(order: Order) -> list[dict[str, Any]]:
    return [
        {
            "order_id": str(order.id),
            "seq": seq,
            "variant_id": a.variant_id.value,
            "cost": a.cost.amount,
            "status": a.status.value,
            "video_url": a.video_url,
            "note": a.note[:500] if a.note else None,
        }
        for seq, a in enumerate(order.attempts)
    ]


def order_from_rows(row: Mapping[str, Any], attempt_rows_: Sequence[Mapping[str, Any]]) -> Order:
    return Order(
        customer=row["customer"],
        tariff=tariff_from_json(row["tariff"]),
        prompt=row["prompt"],
        id=UUID(row["id"]),
        status=OrderStatus(row["status"]),
        attempts=[
            Attempt(
                variant_id=VariantId(a["variant_id"]),
                cost=Money(Decimal(a["cost"])),
                status=AttemptStatus(a["status"]),
                video_url=a.get("video_url"),
                note=a.get("note"),
            )
            for a in sorted(attempt_rows_, key=lambda a: int(a["seq"]))
        ],
    )
