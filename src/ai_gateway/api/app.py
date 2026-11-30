"""App factory. The container builder is injected: production wires MySQL/Redis/OpenRouter,
tests wire in-memory fakes, and the routes cannot tell the difference."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi import FastAPI

from ai_gateway.api.container import Container
from ai_gateway.api.errors import install_error_handlers
from ai_gateway.api.routes import router

ContainerBuilder = Callable[[], AbstractAsyncContextManager[Container]]


def create_app(build_container: ContainerBuilder) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with build_container() as c:
            app.state.container = c
            yield

    app = FastAPI(title="AI Gateway", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)
    app.include_router(router)
    return app
