"""Map domain/application errors to HTTP. One table, so status codes are reviewed in one place."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ai_gateway.application.errors import CatalogNotLoaded, OrderNotFound, UnknownTariff
from ai_gateway.domain.errors import (
    InvalidOrderState,
    NoVariantAvailable,
    SpendingCapReached,
)

STATUS_BY_ERROR: dict[type[Exception], int] = {
    OrderNotFound: 404,
    UnknownTariff: 422,
    InvalidOrderState: 409,
    SpendingCapReached: 409,
    NoVariantAvailable: 503,
    CatalogNotLoaded: 503,
}


def install_error_handlers(app: FastAPI) -> None:
    for error_type, status in STATUS_BY_ERROR.items():
        app.add_exception_handler(error_type, _handler(status, error_type.__name__))


def _handler(status: int, code: str) -> Callable[[Request, Exception], Awaitable[JSONResponse]]:
    async def handle(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status, content={"error": code, "detail": str(exc)})

    return handle
