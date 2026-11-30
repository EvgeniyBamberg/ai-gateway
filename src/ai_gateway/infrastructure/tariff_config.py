"""Load tariff definitions from a TOML file (stdlib tomllib, no extra dependency)."""

from __future__ import annotations

import tomllib
from pathlib import Path

from ai_gateway.application.tariffs import TariffDefinition
from ai_gateway.domain.tariff import QualityClass
from ai_gateway.domain.video import Resolution, VideoSpec

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "config" / "tariffs.toml"


def load_tariff_definitions(path: Path = DEFAULT_PATH) -> list[TariffDefinition]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [
        TariffDefinition(
            code=t["code"],
            quality=QualityClass(t["quality"]),
            spec=VideoSpec(Resolution(t["resolution"]), int(t["duration_s"]), bool(t["audio"])),
            reference_model=t["reference_model"],
            extra_models=tuple(t.get("extra_models", ())),
        )
        for t in data["tariff"]
    ]
