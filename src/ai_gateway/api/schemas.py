"""Request/response models. Money goes out as Decimal (JSON string), never float."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from ai_gateway.application.orders import AttemptTicket, Outcome
from ai_gateway.domain.order import MAX_PROMPT_LENGTH, Order
from ai_gateway.domain.tariff import Tariff


class TariffOut(BaseModel):
    code: str
    quality: str
    resolution: str
    duration_s: int
    audio: bool
    price_usd: Decimal
    reference_model: str

    @classmethod
    def of(cls, t: Tariff) -> TariffOut:
        return cls(
            code=t.code,
            quality=t.quality.value,
            resolution=t.spec.resolution.value,
            duration_s=t.spec.duration_s,
            audio=t.spec.audio,
            price_usd=t.price.amount,
            reference_model=t.reference_model,
        )


class CreateOrderIn(BaseModel):
    customer: str = Field(min_length=1, max_length=100)
    tariff_code: str = Field(min_length=1, max_length=40)
    prompt: str = Field(min_length=3, max_length=MAX_PROMPT_LENGTH)


class AttemptOut(BaseModel):
    no: int
    variant_id: str
    model: str
    cost_usd: Decimal
    status: str
    video_url: str | None
    note: str | None


class OrderOut(BaseModel):
    id: UUID
    customer: str
    tariff_code: str
    prompt: str
    status: str
    price_usd: Decimal
    spending_cap_usd: Decimal
    spent_usd: Decimal
    amount_due_usd: Decimal
    # Our result on this order: what the customer pays minus what providers cost us.
    margin_usd: Decimal
    video_url: str | None
    attempts: list[AttemptOut]

    @classmethod
    def of(cls, o: Order) -> OrderOut:
        accepted = o.accepted_attempt()
        return cls(
            id=o.id,
            customer=o.customer,
            tariff_code=o.tariff.code,
            prompt=o.prompt,
            status=o.status.value,
            price_usd=o.tariff.price.amount,
            spending_cap_usd=o.tariff.spending_cap.amount,
            spent_usd=o.spent().amount,
            amount_due_usd=o.amount_due().amount,
            margin_usd=o.amount_due().amount - o.spent().amount,
            video_url=accepted.video_url if accepted else None,
            attempts=[
                AttemptOut(
                    no=i + 1,
                    variant_id=a.variant_id.value,
                    model=a.variant_id.value.split("@")[0],
                    cost_usd=a.cost.amount,
                    status=a.status,
                    video_url=a.video_url,
                    note=a.note,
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
    video_url: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)


class ConfigOut(BaseModel):
    mode: str
    auto_production: bool
