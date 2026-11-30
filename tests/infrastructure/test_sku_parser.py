"""Parser rules checked against the real OpenRouter response, one rule per test."""

from typing import Any

import pytest

from ai_gateway.domain.money import Money
from ai_gateway.domain.variant import ModelVariant
from ai_gateway.domain.video import Resolution
from ai_gateway.infrastructure.openrouter.sku_parser import parse_model

Models = dict[str, dict[str, Any]]


def variants_of(raw_models: Models, model: str) -> dict[str, ModelVariant]:
    return {v.id.value: v for v in parse_model(raw_models[model]).variants}


def price(raw_models: Models, model: str, variant_id: str) -> Money:
    return variants_of(raw_models, model)[variant_id].price_per_second


@pytest.mark.parametrize(
    ("variant_id", "expected"),
    [
        ("google/veo-3.1-fast@720p+audio", "0.10"),
        ("google/veo-3.1-fast@1080p+audio", "0.12"),  # bare price -> the one unlisted resolution
        ("google/veo-3.1-fast@4k+audio", "0.30"),
        ("google/veo-3.1-fast@720p", "0.08"),
        ("google/veo-3.1-fast@1080p", "0.10"),
        ("google/veo-3.1-fast@4k", "0.25"),
    ],
)
def test_veo_fast_prices_by_resolution_and_audio(
    raw_models: Models, variant_id: str, expected: str
) -> None:
    assert price(raw_models, "google/veo-3.1-fast", variant_id) == Money.usd(expected)


def test_bare_price_covers_every_unlisted_resolution(raw_models: Models) -> None:
    # Veo 3.1 lists only 4K explicitly: the bare $0.40 covers both 720p and 1080p
    for res in ("720p", "1080p"):
        assert price(raw_models, "google/veo-3.1", f"google/veo-3.1@{res}+audio") == Money.usd(
            "0.40"
        )


def test_cents_are_converted_to_dollars(raw_models: Models) -> None:
    model = "x-ai/grok-imagine-video-1.5-lite"
    assert price(raw_models, model, f"{model}@720p+audio") == Money.usd("0.03")


def test_price_without_audio_flag_applies_to_both_modes(raw_models: Models) -> None:
    model = "x-ai/grok-imagine-video-1.5-lite"
    ids = variants_of(raw_models, model)
    assert ids[f"{model}@1080p+audio"].price_per_second == ids[f"{model}@1080p"].price_per_second


def test_model_without_audio_gets_only_silent_variants(raw_models: Models) -> None:
    assert all(not v.audio for v in variants_of(raw_models, "runway/gen-4.5").values())


def test_only_audio_prices_means_no_silent_variant_is_guessed(raw_models: Models) -> None:
    variants = variants_of(raw_models, "google/gemini-omni-1.2-flash")
    assert variants
    assert all(v.audio for v in variants.values())


def test_token_priced_model_is_skipped_not_guessed(raw_models: Models) -> None:
    parsed = parse_model(raw_models["bytedance/seedance-2.5-flash"])
    assert parsed.variants == ()
    assert any("no per-second price" in n for n in parsed.notes)


def test_unsupported_resolution_is_reported_and_not_priced(raw_models: Models) -> None:
    parsed = parse_model(raw_models["google/gemini-omni-1.2-flash"])
    assert {v.resolution for v in parsed.variants} == {
        Resolution.P720,
        Resolution.P1080,
        Resolution.P4K,
    }
    assert any("360p" in n for n in parsed.notes)


def test_minimum_charge_skips_the_whole_model() -> None:
    raw = {
        "id": "test/min-charge",
        "supported_resolutions": ["720p"],
        "supported_durations": [5],
        "pricing_skus": {"cents_per_second_output": "10", "minimum_cents_per_generation": "60"},
    }
    parsed = parse_model(raw)
    assert parsed.variants == ()
    assert "minimum charge" in parsed.notes[0]


def test_model_without_durations_is_skipped(raw_models: Models) -> None:
    assert parse_model(raw_models["heygen/heygen-avatar-6"]).variants == ()


def test_durations_are_discrete_and_auto_marker_is_dropped(raw_models: Models) -> None:
    veo = next(iter(variants_of(raw_models, "google/veo-3.1-fast").values()))
    assert veo.durations_s == {4, 6, 8}
    seedance_raw = raw_models["bytedance/seedance-2.5-flash"]
    assert -1 in seedance_raw["supported_durations"]  # the API's "auto" marker


def test_whole_catalog_parses_without_errors(raw_catalog: dict[str, Any]) -> None:
    total = sum(len(parse_model(m).variants) for m in raw_catalog["data"])
    assert total > 50
