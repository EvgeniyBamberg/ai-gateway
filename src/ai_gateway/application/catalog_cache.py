"""In-memory catalog + tariffs, refreshed from the catalog source in the background.

A failed refresh keeps the previous snapshot: a short OpenRouter outage must not take
tariffs off sale. Before the first successful load nothing can be sold.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from ai_gateway.application.catalog import VariantCatalog
from ai_gateway.application.errors import CatalogNotLoaded
from ai_gateway.application.tariffs import TariffDefinition, build_tariffs
from ai_gateway.domain.tariff import Tariff
from ai_gateway.domain.variant import ModelVariant, VariantId

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _Snapshot:
    tariffs: dict[str, Tariff]
    variants: dict[VariantId, ModelVariant]


class CatalogCache:
    def __init__(self, source: VariantCatalog, definitions: Sequence[TariffDefinition]) -> None:
        self._source = source
        self._definitions = list(definitions)
        self._snapshot: _Snapshot | None = None

    async def refresh(self) -> None:
        catalog = await self._source.fetch()
        built = build_tariffs(self._definitions, catalog.variants)
        for reason in built.unavailable:
            log.warning("tariff unavailable: %s", reason)
        # Swap in one assignment: readers see either the old or the new snapshot, never a mix.
        self._snapshot = _Snapshot(
            tariffs={t.code: t for t in built.tariffs},
            variants={v.id: v for v in catalog.variants},
        )
        log.info(
            "catalog refreshed: %d variants, %d tariffs", len(catalog.variants), len(built.tariffs)
        )

    async def refresh_safely(self) -> None:
        try:
            await self.refresh()
        except Exception:
            log.exception("catalog refresh failed, keeping previous snapshot")

    def tariffs(self) -> Sequence[Tariff]:
        return list(self._loaded().tariffs.values())

    def tariff(self, code: str) -> Tariff | None:
        return self._loaded().tariffs.get(code)

    def variants(self) -> Sequence[ModelVariant]:
        return list(self._loaded().variants.values())

    def variant(self, variant_id: VariantId) -> ModelVariant | None:
        return self._loaded().variants.get(variant_id)

    def _loaded(self) -> _Snapshot:
        if self._snapshot is None:
            raise CatalogNotLoaded("model catalog has not been loaded yet")
        return self._snapshot
