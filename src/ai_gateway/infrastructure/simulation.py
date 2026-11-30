"""Demo mode: free stand-ins for the two paid calls (generation and defect check).

Everything else is real: queue, routing, locking, money. The clip is an honest placeholder:
a real mp4 rendered by ffmpeg that says SIMULATION and shows the model and the prompt.
"""

from __future__ import annotations

import asyncio
import hashlib
import random
import subprocess
import textwrap
import time
import uuid
from pathlib import Path

from ai_gateway.application.errors import GenerationFailed
from ai_gateway.application.ports import GeneratedClip, Review
from ai_gateway.domain.video import VideoSpec

REJECT_REASONS = [
    "деформированы руки персонажа",
    "лицо «плывёт» между кадрами",
    "движение не соответствует промпту",
    "артефакты и мерцание на фоне",
    "объект исчезает посреди ролика",
]
PROVIDER_ERRORS = ["провайдер не ответил за 120 с", "провайдер вернул ошибку 503"]
_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
]
_PALETTE = ["0x1e3a5f", "0x3b2f5c", "0x204a3c", "0x5c3b2f", "0x2f4a5c"]


class SimulatedGenerator:
    def __init__(
        self,
        media_dir: Path,
        media_url: str = "/media",
        delay_s: tuple[float, float] = (3.0, 8.0),
        failure_rate: float = 0.1,
        rng: random.Random | None = None,
    ) -> None:
        self._dir = media_dir
        self._url = media_url.rstrip("/")
        self._delay = delay_s
        self._failure_rate = failure_rate
        self._rng = rng or random.Random()
        self._dir.mkdir(parents=True, exist_ok=True)

    async def generate(self, model: str, prompt: str, spec: VideoSpec) -> GeneratedClip:
        started = time.monotonic()
        await asyncio.sleep(self._rng.uniform(*self._delay))
        if self._rng.random() < self._failure_rate:
            raise GenerationFailed(f"{self._rng.choice(PROVIDER_ERRORS)} (симуляция)")

        name = f"{uuid.uuid4().hex}.mp4"
        caption = _caption(model, prompt, spec)
        # ffmpeg is blocking; a thread keeps the event loop free and works on any loop type.
        await asyncio.to_thread(_render, self._dir / name, caption, spec, _color(model))
        return GeneratedClip(
            url=f"{self._url}/{name}",
            local_path=str(self._dir / name),
            latency_ms=(time.monotonic() - started) * 1000,
        )


class SimulatedChecker:
    def __init__(
        self,
        accept_rate: float = 0.4,
        delay_s: float = 1.0,
        rng: random.Random | None = None,
    ) -> None:
        self._accept_rate = accept_rate
        self._delay = delay_s
        self._rng = rng or random.Random()

    async def review(self, clip: GeneratedClip, prompt: str) -> Review:
        await asyncio.sleep(self._delay)
        if self._rng.random() < self._accept_rate:
            return Review(accepted=True, note="дефектов не найдено (симуляция)")
        return Review(accepted=False, note=f"{self._rng.choice(REJECT_REASONS)} (симуляция)")


def _caption(model: str, prompt: str, spec: VideoSpec) -> str:
    short = textwrap.shorten(prompt, width=110, placeholder="…")
    lines = textwrap.wrap(f"«{short}»", width=40)[:3]
    sound = "со звуком" if spec.audio else "без звука"
    return "\n".join(
        [
            "СИМУЛЯЦИЯ · ДЕМО-РЕЖИМ",
            "",
            model,
            f"{spec.resolution} · {spec.duration_s} сек · {sound}",
            "",
            *lines,
        ]
    )


def _color(model: str) -> str:
    return _PALETTE[int(hashlib.sha1(model.encode()).hexdigest(), 16) % len(_PALETTE)]


def _ff_path(path: Path) -> str:
    """Path inside an ffmpeg filter: forward slashes, drive colon escaped."""
    return path.as_posix().replace(":", r"\:")


def _render(target: Path, caption: str, spec: VideoSpec, color: str) -> None:
    font = next((Path(f) for f in _FONT_CANDIDATES if Path(f).exists()), None)
    if font is None:
        raise RuntimeError("no font for ffmpeg drawtext found, see _FONT_CANDIDATES")
    text_file = target.with_suffix(".txt")
    # textfile avoids filter escaping hell. newline="\n": on Windows the default \r\n makes
    # ffmpeg draw every line break twice.
    text_file.write_text(caption, encoding="utf-8", newline="\n")
    drawtext = (
        f"drawtext=fontfile='{_ff_path(font)}':textfile='{_ff_path(text_file)}'"
        # Top-left anchored: ffmpeg's text_h centering is unreliable for multi-line text.
        ":fontcolor=white:fontsize=40:line_spacing=14:x=90:y=90"
    )
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=1280x720:d={spec.duration_s}:r=24",
                "-vf",
                drawtext,
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(target),
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )
    finally:
        text_file.unlink(missing_ok=True)
