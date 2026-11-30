"""How often a model variant produces a clip that passes the defect check.

Without data we assume 1 good clip per 5 attempts (20%): that is the planning assumption
the tariffs were built on. The prior works like 5 imaginary attempts with 1 success,
so early real results move the rate gradually instead of jumping to 0% or 100%.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

PRIOR_ATTEMPTS = 5
PRIOR_ACCEPTED = 1


@dataclass(slots=True)
class AcceptanceStats:
    attempts: int = 0
    accepted: int = 0

    def record(self, accepted: bool) -> None:
        self.attempts += 1
        if accepted:
            self.accepted += 1

    def rate(self) -> Decimal:
        return Decimal(self.accepted + PRIOR_ACCEPTED) / Decimal(self.attempts + PRIOR_ATTEMPTS)
