"""Domain errors. Infrastructure and API layers translate them, never the other way round."""


class DomainError(Exception):
    """Base class for business-rule violations."""


class NoVariantAvailable(DomainError):
    """No model variant can serve the tariff right now (allowed models, health, cost or cap)."""


class SpendingCapReached(DomainError):
    """The next attempt would push order spending over the tariff's worst-case cap."""


class InvalidOrderState(DomainError):
    """The operation is not allowed in the order's current state."""
