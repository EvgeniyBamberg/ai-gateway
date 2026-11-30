"""Command line: `uv run ai-gateway catalog` shows live variants and tariff prices."""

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
    print(f"{'tariff':<15}{'attempt':>10}{'worst case':>12}{'price':>8}  reference")
    for t in result.tariffs:
        print(
            f"{t.code:<15}{t.reference_attempt_cost!s:>10}{t.spending_cap!s:>12}"
            f"{t.price!s:>8}  {t.reference_model}"
        )
    for reason in result.unavailable:
        print(f"UNAVAILABLE {reason}")
    if verbose:
        print("\nNotes:")
        for note in snapshot.skipped:
            print(f"  {note}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="ai-gateway")
    sub = parser.add_subparsers(dest="command", required=True)
    catalog = sub.add_parser("catalog", help="fetch OpenRouter catalog and price tariffs")
    catalog.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if args.command == "catalog":
        asyncio.run(_show_catalog(args.verbose))
