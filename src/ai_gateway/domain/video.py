"""What the customer wants to get: resolution, duration, sound."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Resolution(StrEnum):
    P480 = "480p"
    P720 = "720p"
    P1080 = "1080p"
    P2K = "2k"
    P4K = "4k"


@dataclass(frozen=True, slots=True)
class VideoSpec:
    resolution: Resolution
    duration_s: int
    audio: bool = True

    def __post_init__(self) -> None:
        if self.duration_s <= 0:
            raise ValueError(f"duration must be positive, got {self.duration_s}")
