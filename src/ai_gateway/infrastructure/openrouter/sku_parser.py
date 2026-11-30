"""Turn OpenRouter `pricing_skus` into model variants with a USD price per second.

The API mixes units and naming: dollars per second, cents per second, per token,
per megapixel-second, surcharges, minimum charges. Rules:

1. Only per-second prices are imported (dollars or cents). Everything else is reported.
2. A model with a minimum charge per generation is skipped whole: our cost formula
   (price x duration) would underestimate it.
3. A price without a resolution is the model's base price: it applies to every supported
   resolution that has no price of its own. Veo 3.1 Fast lists 720p and 4K explicitly
   and the bare price covers the remaining 1080p.
4. A price without an audio flag applies to both audio modes. A model that cannot
   generate audio gets only no-audio variants.
5. More specific beats less specific: explicit audio flag outranks resolution.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ai_gateway.domain.money import Money
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.domain.video import Resolution

_RES = r"(?:_(?P<res>\d+p|2k|4k))?"
_AUDIO = r"(?:_(?P<audio>with_audio|without_audio))?"
_PER_SECOND: list[tuple[re.Pattern[str], Decimal]] = [
    (re.compile(rf"^duration_seconds{_AUDIO}{_RES}$"), Decimal(1)),
    (re.compile(rf"^cents_per_second_output{_RES}$"), Decimal("0.01")),
    (re.compile(rf"^cents_per_video_output_second{_RES}$"), Decimal("0.01")),
]
_BLOCKERS = {"minimum_cents_per_generation"}
_KNOWN_RESOLUTIONS = {r.value: r for r in Resolution}


@dataclass(frozen=True, slots=True)
class _Price:
    audio: bool | None
    resolution: Resolution | None
    usd_per_second: Decimal


@dataclass(frozen=True, slots=True)
class ParsedModel:
    variants: tuple[ModelVariant, ...]
    notes: tuple[str, ...]


def parse_model(raw: Mapping[str, Any]) -> ParsedModel:
    model = str(raw["id"])
    skus: Mapping[str, str] = raw.get("pricing_skus") or {}
    resolutions = [str(r).lower() for r in raw.get("supported_resolutions") or []]
    durations = frozenset(int(d) for d in raw.get("supported_durations") or [] if int(d) > 0)

    if blockers := _BLOCKERS & skus.keys():
        return ParsedModel((), (f"{model}: skipped, minimum charge {sorted(blockers)}",))
    if not resolutions or not durations:
        return ParsedModel((), (f"{model}: skipped, no resolutions or durations listed",))

    notes = [
        f"{model}: unsupported resolution {r}" for r in resolutions if r not in _KNOWN_RESOLUTIONS
    ]
    supported = [_KNOWN_RESOLUTIONS[r] for r in resolutions if r in _KNOWN_RESOLUTIONS]
    prices, ignored = _parse_skus(skus)
    notes += [f"{model}: ignored price key {key}" for key in ignored]
    if not prices:
        return ParsedModel((), (*notes, f"{model}: skipped, no per-second price"))

    audio_modes = [True, False] if raw.get("generate_audio") else [False]
    variants = [
        ModelVariant(
            model=model,
            resolution=res,
            audio=audio,
            price_per_second=Money(price),
            durations_s=durations,
        )
        for audio in audio_modes
        for res in supported
        if (price := _best_price(prices, audio, res)) is not None
    ]
    return ParsedModel(tuple(variants), tuple(notes))


def _parse_skus(skus: Mapping[str, str]) -> tuple[list[_Price], list[str]]:
    prices: list[_Price] = []
    ignored: list[str] = []
    for key, value in skus.items():
        price = _parse_key(key, value)
        if price is None:
            ignored.append(key)
        else:
            prices.append(price)
    return prices, ignored


def _parse_key(key: str, value: str) -> _Price | None:
    """None = not a per-second price we understand (other unit, or e.g. 360p)."""
    for pattern, to_usd in _PER_SECOND:
        match = pattern.match(key)
        if match is None:
            continue
        audio, res = match.groupdict().get("audio"), match.group("res")
        if res is not None and res not in _KNOWN_RESOLUTIONS:
            return None
        return _Price(
            audio=None if audio is None else audio == "with_audio",
            resolution=_KNOWN_RESOLUTIONS[res] if res else None,
            usd_per_second=Decimal(value) * to_usd,
        )
    return None


def _best_price(prices: list[_Price], audio: bool, res: Resolution) -> Decimal | None:
    matching = [p for p in prices if p.audio in (audio, None) and p.resolution in (res, None)]
    if not matching:
        return None
    best = max(matching, key=lambda p: (p.audio is not None, p.resolution is not None))
    return best.usd_per_second
