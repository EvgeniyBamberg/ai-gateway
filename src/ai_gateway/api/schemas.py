"""Request/response models. Money goes out as Decimal (JSON string), never float."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from ai_gateway.application.orders import AttemptTicket, Outcome
from ai_gateway.domain.order import Order
from ai_gateway.domain.tariff import Tariff


class TariffOut(BaseModel):
    code: str
    quality: str
    resolution: str
    duration_s: int
    audio: bool
    price_usd: Decimal

    @classmethod
    def of(cls, t: Tariff) -> TariffOut:
        return cls(
            code=t.code,
            quality=t.quality.value,
            resolution=t.spec.resolution.value,
            duration_s=t.spec.duration_s,
            audio=t.spec.audio,
            price_usd=t.price.amount,
        )


class CreateOrderIn(BaseModel):
    customer: str = Field(min_length=1, max_length=100)
    tariff_code: str = Field(min_length=1, max_length=40)


class AttemptOut(BaseModel):
    no: int
    variant_id: str
    cost_usd: Decimal
    status: str


class OrderOut(BaseModel):
    id: UUID
    customer: str
    tariff_code: str
    status: str
    price_usd: Decimal
    spending_cap_usd: Decimal
    spent_usd: Decimal
    amount_due_usd: Decimal
    attempts: list[AttemptOut]

    @classmethod
    def of(cls, o: Order) -> OrderOut:
        return cls(
            id=o.id,
            customer=o.customer,
            tariff_code=o.tariff.code,
            status=o.status.value,
            price_usd=o.tariff.price.amount,
            spending_cap_usd=o.tariff.spending_cap.amount,
            spent_usd=o.spent().amount,
            amount_due_usd=o.amount_due().amount,
            attempts=[
                AttemptOut(
                    no=i + 1, variant_id=a.variant_id.value, cost_usd=a.cost.amount, status=a.status
                )
                for i, a in enumerate(o.attempts)
            ],
        )


class AttemptTicketOut(BaseModel):
    order_id: UUID
    attempt_no: int
    variant_id: str
    model: str
    cost_usd: Decimal
    fallbacks: list[str]

    @classmethod
    def of(cls, t: AttemptTicket) -> AttemptTicketOut:
        return cls(
            order_id=t.order_id,
            attempt_no=t.attempt_no,
            variant_id=t.variant_id.value,
            model=t.model,
            cost_usd=t.cost.amount,
            fallbacks=[f.value for f in t.fallbacks],
        )


class AttemptResultIn(BaseModel):
    outcome: Outcome
    latency_ms: float | None = Field(default=None, ge=0)
