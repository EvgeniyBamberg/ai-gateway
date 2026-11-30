"""Model catalog port: where variants and their prices come from."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ai_gateway.domain.variant import ModelVariant


@dataclass(frozen=True, slots=True)
class CatalogSnapshot:
    variants: tuple[ModelVariant, ...]
    # Human-readable reasons why some models or prices were not imported.
    # Unknown pricing is skipped and reported, never guessed.
    skipped: tuple[str, ...]


class VariantCatalog(Protocol):
    async def fetch(self) -> CatalogSnapshot: ...
