"""Budget aggregate: the only place that decides whether a project may spend money."""

from __future__ import annotations

from dataclasses import dataclass, field

from ai_gateway.domain.errors import BudgetExceeded
from ai_gateway.domain.money import Money


@dataclass(slots=True)
class Budget:
    project: str
    limit: Money
    spent: Money = field(default_factory=Money.zero)

    def remaining(self) -> Money:
        if self.spent >= self.limit:
            return Money.zero()
        return self.limit - self.spent

    def can_afford(self, cost: Money) -> bool:
        return cost <= self.remaining()

    def charge(self, cost: Money) -> None:
        if not self.can_afford(cost):
            raise BudgetExceeded(
                f"project {self.project!r}: cost {cost} exceeds remaining {self.remaining()}"
            )
        self.spent = self.spent + cost
