"""Build a timeline JSON from ayahs and image ranges."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable


@dataclass
class TimelineAyah:
    number: int
    text: str
    audio_path: str
    start: float
    end: float
    duration: float


@dataclass
class TimelineImage:
    path: str
    ayah_start: int
    ayah_end: int
    start: float
    end: float
    effect: str = "ken_burns_in"


@dataclass
class Timeline:
    duration_total: float
    ayahs: list[TimelineAyah] = field(default_factory=list)
    images: list[TimelineImage] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "duration_total": self.duration_total,
            "ayahs": [asdict(a) for a in self.ayahs],
            "images": [asdict(i) for i in self.images],
        }


def build_timeline(
    ayahs: Iterable,
    image_ranges: list[dict],
    gap: float = 0.0,
) -> Timeline:
    """ayahs: list[Ayah]; image_ranges: [{path, ayah_start, ayah_end, effect?}]"""
    t = 0.0
    timeline_ayahs: list[TimelineAyah] = []
    for a in ayahs:
        ta = TimelineAyah(
            number=a.number,
            text=a.text,
            audio_path=str(a.audio_path),
            start=t,
            end=t + a.duration,
            duration=a.duration,
        )
        timeline_ayahs.append(ta)
        t += a.duration + gap

    ayah_to_start = {a.number: a.start for a in timeline_ayahs}
    ayah_to_end = {a.number: a.end for a in timeline_ayahs}

    timeline_images: list[TimelineImage] = []
    for ir in image_ranges:
        a_s = ir["ayah_start"]
        a_e = ir["ayah_end"]
        start = ayah_to_start.get(a_s, 0.0)
        end = ayah_to_end.get(a_e, t)
        timeline_images.append(
            TimelineImage(
                path=ir["path"],
                ayah_start=a_s,
                ayah_end=a_e,
                start=start,
                end=end,
                effect=ir.get("effect", "ken_burns_in"),
            )
        )

    return Timeline(duration_total=t, ayahs=timeline_ayahs, images=timeline_images)
