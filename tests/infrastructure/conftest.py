import json
from pathlib import Path
from typing import Any

import pytest

FIXTURE = Path(__file__).parent.parent / "fixtures" / "openrouter_videos_models.json"


@pytest.fixture(scope="session")
def raw_catalog() -> dict[str, Any]:
    """Real response of GET /api/v1/videos/models captured on 2026-11-30."""
    data: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return data


@pytest.fixture(scope="session")
def raw_models(raw_catalog: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["id"]: m for m in raw_catalog["data"]}
