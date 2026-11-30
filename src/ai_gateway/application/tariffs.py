"""Build sellable tariffs from definitions + the current catalog.

A definition names the reference model; its price comes from the catalog at build time.
If the reference variant is missing (model removed, price format changed), the tariff is
not built and the reason is reported: selling it at a stale price could break the margin.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ai_gateway.domain.tariff import QualityClass, Tariff
from ai_gateway.domain.variant import ModelVariant, VariantId
from ai_gateway.domain.video import VideoSpec


@dataclass(frozen=True, slots=True)
class TariffDefinition:
    code: str
    quality: QualityClass
    spec: VideoSpec
    reference_model: str
    extra_models: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TariffBuildResult:
    tariffs: tuple[Tariff, ...]
    unavailable: tuple[str, ...]


def build_tariffs(
    definitions: Sequence[TariffDefinition], variants: Iterable[ModelVariant]
) -> TariffBuildResult:
    by_id = {v.id: v for v in variants}
    tariffs: list[Tariff] = []
    unavailable: list[str] = []
    for d in definitions:
        ref_id = VariantId.of(d.reference_model, d.spec.resolution, d.spec.audio)
        reference = by_id.get(ref_id)
        if reference is None:
            unavailable.append(f"{d.code}: reference {ref_id.value} not in catalog")
        elif not reference.can_render(d.spec):
            unavailable.append(f"{d.code}: {ref_id.value} cannot render {d.spec.duration_s}s")
        else:
            tariffs.append(Tariff.priced_by(d.code, d.quality, d.spec, reference, d.extra_models))
    return TariffBuildResult(tuple(tariffs), tuple(unavailable))
