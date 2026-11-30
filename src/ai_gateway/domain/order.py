"""Order aggregate: one customer, one tariff, attempts until a clip is accepted or the cap is hit.

Attempts are two-phase: `begin_attempt` reserves the cost before money is spent at the
provider, then `complete_attempt` or `abort_attempt` closes it. One attempt at a time.
Assumption: a provider error (generation never produced) is not billed by the provider.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID, uuid4

from ai_gateway.domain.errors import InvalidOrderState, SpendingCapReached
from ai_gateway.domain.money import Money
from ai_gateway.domain.tariff import Tariff
from ai_gateway.domain.variant import VariantId


class OrderStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    ACCEPTED = "accepted"
    FAILED = "failed"


class AttemptStatus(StrEnum):
    RUNNING = "running"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    ERRORED = "errored"


MAX_PROMPT_LENGTH = 2000


@dataclass(slots=True)
class Attempt:
    variant_id: VariantId
    cost: Money
    status: AttemptStatus = AttemptStatus.RUNNING
    video_url: str | None = None
    # Why the clip was accepted/rejected, or what the provider error was.
    note: str | None = None

    @property
    def is_billed(self) -> bool:
        return self.status is not AttemptStatus.ERRORED


@dataclass(slots=True)
class Order:
    customer: str
    tariff: Tariff
    prompt: str
    id: UUID = field(default_factory=uuid4)
    status: OrderStatus = OrderStatus.IN_PROGRESS
    attempts: list[Attempt] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.prompt.strip():
            raise ValueError("prompt cannot be empty")
        if len(self.prompt) > MAX_PROMPT_LENGTH:
            raise ValueError(f"prompt is longer than {MAX_PROMPT_LENGTH} characters")

    def spent(self) -> Money:
        return sum((a.cost for a in self.attempts if a.is_billed), Money.zero())

    def remaining_cap(self) -> Money:
        cap, spent = self.tariff.spending_cap, self.spent()
        return cap - spent if spent < cap else Money.zero()

    def amount_due(self) -> Money:
        """The customer pays only for an accepted clip."""
        return self.tariff.price if self.status is OrderStatus.ACCEPTED else Money.zero()

    def ensure_ready_for_attempt(self) -> None:
        """Check before routing: a closed order must not be reported as 'no variant available'."""
        self._require_in_progress()
        if self.running_attempt() is not None:
            raise InvalidOrderState(f"order {self.id}: an attempt is already running")

    def begin_attempt(self, variant_id: VariantId, cost: Money) -> Attempt:
        self.ensure_ready_for_attempt()
        if cost > self.remaining_cap():
            raise SpendingCapReached(
                f"order {self.id}: attempt {cost} exceeds remaining cap {self.remaining_cap()}"
            )
        attempt = Attempt(variant_id=variant_id, cost=cost)
        self.attempts.append(attempt)
        return attempt

    def complete_attempt(
        self, accepted: bool, video_url: str | None = None, note: str | None = None
    ) -> None:
        attempt = self._require_running()
        attempt.status = AttemptStatus.ACCEPTED if accepted else AttemptStatus.REJECTED
        attempt.video_url, attempt.note = video_url, note
        if accepted:
            self.status = OrderStatus.ACCEPTED

    def abort_attempt(self, note: str | None = None) -> None:
        attempt = self._require_running()
        attempt.status, attempt.note = AttemptStatus.ERRORED, note

    def accepted_attempt(self) -> Attempt | None:
        return next((a for a in self.attempts if a.status is AttemptStatus.ACCEPTED), None)

    def give_up(self) -> None:
        self._require_in_progress()
        if self.running_attempt() is not None:
            raise InvalidOrderState(f"order {self.id}: finish the running attempt first")
        self.status = OrderStatus.FAILED

    def running_attempt(self) -> Attempt | None:
        return next((a for a in self.attempts if a.status is AttemptStatus.RUNNING), None)

    def _require_running(self) -> Attempt:
        attempt = self.running_attempt()
        if attempt is None:
            raise InvalidOrderState(f"order {self.id}: no running attempt")
        return attempt

    def _require_in_progress(self) -> None:
        if self.status is not OrderStatus.IN_PROGRESS:
            raise InvalidOrderState(f"order {self.id} is already {self.status}")
