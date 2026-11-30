"""App factory. The container builder is injected: production wires MySQL/Redis/RabbitMQ,
tests wire in-memory fakes, and the routes cannot tell the difference.

URL layout: /api/* JSON API, /media/* generated clips, / the web app (single page).
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from ai_gateway.api.container import Container
from ai_gateway.api.errors import install_error_handlers
from ai_gateway.api.routes import router

ContainerBuilder = Callable[[], AbstractAsyncContextManager[Container]]


def create_app(
    build_container: ContainerBuilder,
    media_dir: Path | None = None,
    web_dir: Path | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with build_container() as c:
            app.state.container = c
            yield

    app = FastAPI(title="AI Gateway", version="0.2.0", lifespan=lifespan, docs_url="/api/docs")
    install_error_handlers(app)
    app.include_router(router)
    if media_dir is not None:
        media_dir.mkdir(parents=True, exist_ok=True)
        app.mount("/media", StaticFiles(directory=media_dir), name="media")
    if web_dir is not None and (web_dir / "index.html").exists():
        # Mounted last: /api and /media win, everything else is the web app.
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app
