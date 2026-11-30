import random
import shutil
from pathlib import Path

import pytest

from ai_gateway.application.errors import GenerationFailed
from ai_gateway.domain.video import Resolution, VideoSpec
from ai_gateway.infrastructure.simulation import SimulatedChecker, SimulatedGenerator

SPEC = VideoSpec(Resolution.P720, duration_s=2)
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@needs_ffmpeg
async def test_renders_a_real_mp4_with_cyrillic_prompt(tmp_path: Path) -> None:
    gen = SimulatedGenerator(tmp_path, delay_s=(0, 0), failure_rate=0, rng=random.Random(1))
    clip = await gen.generate("google/veo-3.1-lite", "кот-бариста: «латте-арт» 100%", SPEC)

    assert clip.local_path is not None
    video = Path(clip.local_path)
    assert video.stat().st_size > 1000
    assert video.read_bytes()[4:8] == b"ftyp"  # mp4 container signature
    assert clip.url == f"/media/{video.name}"
    assert list(tmp_path.glob("*.txt")) == []  # caption temp file cleaned up


async def test_provider_failure_is_simulated(tmp_path: Path) -> None:
    gen = SimulatedGenerator(tmp_path, delay_s=(0, 0), failure_rate=1.0)
    with pytest.raises(GenerationFailed, match="симуляция"):
        await gen.generate("m", "prompt", SPEC)


async def test_checker_verdicts_follow_accept_rate() -> None:
    checker = SimulatedChecker(accept_rate=0.4, delay_s=0, rng=random.Random(7))
    clip = None
    verdicts = [(await checker.review(clip, "p")).accepted for _ in range(500)]  # type: ignore[arg-type]
    assert 0.3 < sum(verdicts) / len(verdicts) < 0.5
