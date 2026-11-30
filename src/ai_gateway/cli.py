"""Command line.

uv run ai-gateway catalog [--verbose]   live variants and tariff prices
uv run ai-gateway db-init               create tables (idempotent)
uv run ai-gateway serve [--port 8000]   run the HTTP API
"""

from __future__ import annotations

import argparse
import asyncio

import httpx

from ai_gateway.application.tariffs import build_tariffs
from ai_gateway.infrastructure.openrouter.catalog_client import OpenRouterVideoCatalog
from ai_gateway.infrastructure.tariff_config import load_tariff_definitions


async def _show_catalog(verbose: bool) -> None:
    async with httpx.AsyncClient() as client:
        snapshot = await OpenRouterVideoCatalog(client).fetch()
    result = build_tariffs(load_tariff_definitions(), snapshot.variants)

    models = {v.model for v in snapshot.variants}
    print(f"Catalog: {len(snapshot.variants)} variants of {len(models)} models")
    print(f"Skipped/ignored: {len(snapshot.skipped)} notes (--verbose to list)\n")
    print(f"{'tariff':<15}{'attempt':>10}{'worst case':>12}{'price':>9}  reference")
    for t in result.tariffs:
        print(
            f"{t.code:<15}{t.reference_attempt_cost!s:>10}{t.spending_cap!s:>12}"
            f"{t.price!s:>9}  {t.reference_model}"
        )
    for reason in result.unavailable:
        print(f"UNAVAILABLE {reason}")
    if verbose:
        print("\nNotes:")
        for note in snapshot.skipped:
            print(f"  {note}")


async def _db_init(reset: bool) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    from ai_gateway.infrastructure.mysql.tables import metadata
    from ai_gateway.infrastructure.settings import Settings

    engine = create_async_engine(Settings().database_url)
    async with engine.begin() as conn:
        if reset:  # dev only: no migrations tool yet, schema changes need a rebuild
            await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    await engine.dispose()
    print("tables ready:", ", ".join(metadata.tables))


def _serve(port: int) -> None:
    import uvicorn

    uvicorn.run("ai_gateway.api.main:app", host="127.0.0.1", port=port)


def main() -> None:
    parser = argparse.ArgumentParser(prog="ai-gateway")
    sub = parser.add_subparsers(dest="command", required=True)
    catalog = sub.add_parser("catalog", help="fetch OpenRouter catalog and price tariffs")
    catalog.add_argument("--verbose", action="store_true")
    db_init = sub.add_parser("db-init", help="create database tables")
    db_init.add_argument("--reset", action="store_true", help="drop all tables first (dev only)")
    serve = sub.add_parser("serve", help="run the HTTP API")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.command == "catalog":
        asyncio.run(_show_catalog(args.verbose))
    elif args.command == "db-init":
        asyncio.run(_db_init(args.reset))
    elif args.command == "serve":
        _serve(args.port)
