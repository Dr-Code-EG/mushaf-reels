"""Build .ass subtitle file for Arabic Quranic text."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class AssStyle:
    font_name: str = "Amiri"
    font_size: int = 130
    primary_color: str = "&H00FFFFFF"  # white
    outline_color: str = "&H80000000"  # semi-transparent black outline
    back_color: str = "&H50000000"  # shadow
    bold: int = 0
    outline: float = 3.0
    shadow: float = 2.0
    alignment: int = 2  # bottom-center; 5=middle-center
    margin_l: int = 80
    margin_r: int = 80
    margin_v: int = 280


def _to_arabic_indic(n: int) -> str:
    mapping = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
    return str(n).translate(mapping)


def _format_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    seconds -= h * 3600
    m = int(seconds // 60)
    seconds -= m * 60
    s = int(seconds)
    cs = int(round((seconds - s) * 100))
    if cs >= 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass(
    output_path: Path,
    width: int,
    height: int,
    ayahs: list,
    style: AssStyle,
    fade_ms: int = 350,
) -> Path:
    """Write a v4+ ASS file with one Dialogue per ayah."""
    header = f"""[Script Info]
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.601
PlayResX: {width}
PlayResY: {height}
Collisions: Normal
Timer: 100.0000

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Quran,{style.font_name},{style.font_size},{style.primary_color},&H000000FF,{style.outline_color},{style.back_color},{style.bold},0,0,0,100,100,0,0,1,{style.outline},{style.shadow},{style.alignment},{style.margin_l},{style.margin_r},{style.margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    lines = [header]
    for a in ayahs:
        start = _format_time(a.start)
        end = _format_time(a.end)
        text = a.text.replace("\n", " ").strip()
        ar_num = _to_arabic_indic(a.number)
        text = f"{text} ﴿{ar_num}﴾"
        # Fade animation
        tags = f"{{\\fad({fade_ms},{fade_ms})}}"
        lines.append(
            f"Dialogue: 0,{start},{end},Quran,,0,0,0,,{tags}{text}\n"
        )

    output_path.write_text("".join(lines), encoding="utf-8")
    return output_path
