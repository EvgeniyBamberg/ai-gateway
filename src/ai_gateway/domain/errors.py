"""Domain errors. Infrastructure and API layers translate them, never the other way round."""


class DomainError(Exception):
    """Base class for business-rule violations."""


class NoProviderAvailable(DomainError):
    """No provider can serve the request right now (modality, health, latency or budget)."""


class BudgetExceeded(DomainError):
    """The project cannot afford the operation."""
