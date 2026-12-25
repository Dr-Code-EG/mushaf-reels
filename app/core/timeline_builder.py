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
    translation: str = ""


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


def build_timeline(ayahs: Iterable, image_ranges: list[dict],
                   gap: float = 0.0) -> Timeline:
    """ayahs: list[Ayah]; image_ranges: [{path, ayah_start, ayah_end, effect?}]

    Image ranges are normalized so they tile the whole video with no gaps
    or overlaps: sorted by ayah, clamped to the ayah range, the first
    starts at 0, each ends where the next begins, the last ends at the
    total duration. Without this, a range that does not cover every ayah
    silently produced a video shorter than the audio.
    """
    t = 0.0
    timeline_ayahs: list[TimelineAyah] = []
    for a in ayahs:
        timeline_ayahs.append(TimelineAyah(
            number=a.number, text=a.text, audio_path=str(a.audio_path),
            start=t, end=t + a.duration, duration=a.duration,
            translation=getattr(a, "translation", "") or "",
        ))
        t += a.duration + gap
    if not timeline_ayahs:
        return Timeline(duration_total=0.0)

    first, last = timeline_ayahs[0].number, timeline_ayahs[-1].number
    ayah_to_start = {a.number: a.start for a in timeline_ayahs}
    ayah_to_end = {a.number: a.end for a in timeline_ayahs}

    ranges = []
    for ir in image_ranges or []:
        a_s = max(first, min(int(ir.get("ayah_start", first)), last))
        a_e = max(a_s, min(int(ir.get("ayah_end", last)), last))
        ranges.append((a_s, a_e, ir))
    ranges.sort(key=lambda r: (r[0], r[1]))

    timeline_images: list[TimelineImage] = []
    for idx, (a_s, a_e, ir) in enumerate(ranges):
        start = 0.0 if idx == 0 else ayah_to_start.get(a_s, 0.0)
        if idx + 1 < len(ranges):
            end = ayah_to_start.get(ranges[idx + 1][0], ayah_to_end.get(a_e, t))
        else:
            end = t
        if end <= start:  # fully overlapped by the next range; skip
            continue
        if timeline_images and start < timeline_images[-1].end:
            start = timeline_images[-1].end
            if end <= start:
                continue
        timeline_images.append(TimelineImage(
            path=ir["path"], ayah_start=a_s, ayah_end=a_e,
            start=start, end=end, effect=ir.get("effect", "ken_burns_in"),
        ))
    # Re-tile after any skips so durations sum to the total.
    for idx, img in enumerate(timeline_images):
        img.start = 0.0 if idx == 0 else timeline_images[idx - 1].end
        if idx == len(timeline_images) - 1:
            img.end = t
    return Timeline(duration_total=t, ayahs=timeline_ayahs, images=timeline_images)
