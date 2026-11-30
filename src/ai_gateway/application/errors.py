"""Application-level errors: things the domain does not know about (lookups, catalog)."""


class ApplicationError(Exception):
    """Base class for use-case failures that are not business-rule violations."""


class OrderNotFound(ApplicationError):
    pass


class UnknownTariff(ApplicationError):
    pass


class GenerationFailed(ApplicationError):
    """The provider did not produce a clip (timeout, error, content filter)."""


class CatalogNotLoaded(ApplicationError):
    """Tariffs cannot be sold before the model catalog has been loaded at least once."""
