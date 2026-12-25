"""Build .ass subtitle file: Quran text, optional translation, watermark, title."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class AssStyle:
    font_name: str = "Amiri"
    font_size: int = 130
    primary_color: str = "&H00FFFFFF"
    outline_color: str = "&H80000000"
    back_color: str = "&H50000000"
    bold: int = 0
    outline: float = 3.0
    shadow: float = 2.0
    alignment: int = 2  # bottom-center; 5=middle-center
    margin_l: int = 80
    margin_r: int = 80
    margin_v: int = 280


# ASS numpad alignments for watermark corners.
WATERMARK_ALIGNMENTS = {
    "top_right": 9, "top_left": 7, "top_center": 8,
    "bottom_right": 3, "bottom_left": 1, "bottom_center": 2,
}


def _to_arabic_indic(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _format_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    seconds -= h * 3600
    m = int(seconds // 60)
    seconds -= m * 60
    s = int(seconds)
    cs = int(round((seconds - s) * 100))
    if cs >= 100:
        cs, s = 0, s + 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
            .replace("\r", " ").replace("\n", " ").strip())


def _style_line(name, font, size, color, outline_color, back, bold,
                outline, shadow, alignment, margin_v):
    return (f"Style: {name},{font},{size},{color},&H000000FF,{outline_color},"
            f"{back},{bold},0,0,0,100,100,0,0,1,{outline},{shadow},"
            f"{alignment},80,80,{margin_v},1\n")


def build_ass(output_path: Path, width: int, height: int, ayahs: list,
              style: AssStyle, fade_ms: int = 350,
              watermark_text: str = "", watermark_position: str = "top_right",
              watermark_size: int = 44, watermark_opacity: float = 0.75,
              surah_title: str = "") -> Path:
    """Write a v4+ ASS file: one Dialogue per ayah (+translation), plus
    optional full-duration watermark and surah title."""
    total = ayahs[-1].end if ayahs else 0.0
    trans_size = max(30, int(style.font_size * 0.38))
    # Translation sits below the Quran text when that is bottom-aligned;
    # otherwise it keeps its own bottom strip.
    if style.alignment in (1, 2, 3):
        trans_margin = max(50, style.margin_v - int(style.font_size * 1.15) - 70)
    else:
        trans_margin = 110
    alpha = int(round((1.0 - max(0.0, min(1.0, watermark_opacity))) * 255))
    wm_color = f"&H{alpha:02X}FFFFFF"
    wm_align = WATERMARK_ALIGNMENTS.get(watermark_position, 9)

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
"""
    header += _style_line("Quran", style.font_name, style.font_size,
                          style.primary_color, style.outline_color,
                          style.back_color, style.bold, style.outline,
                          style.shadow, style.alignment, style.margin_v)
    header += _style_line("Translation", "Amiri", trans_size,
                          style.primary_color, style.outline_color,
                          style.back_color, 0, max(1.5, style.outline - 1),
                          style.shadow, 2, trans_margin)
    header += _style_line("Watermark", "Amiri", watermark_size, wm_color,
                          "&H80000000", "&H00000000", 0, 2, 1, wm_align, 60)
    header += _style_line("Title", style.font_name,
                          max(48, int(style.font_size * 0.55)),
                          style.primary_color, style.outline_color,
                          style.back_color, 0, style.outline, style.shadow, 8, 70)
    header += "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"

    lines = [header]
    for a in ayahs:
        start, end = _format_time(a.start), _format_time(a.end)
        text = f"{_escape(a.text)} ﴿{_to_arabic_indic(a.number)}﴾"
        tags = f"{{\\fad({fade_ms},{fade_ms})}}"
        lines.append(f"Dialogue: 0,{start},{end},Quran,,0,0,0,,{tags}{text}\n")
        translation = _escape(getattr(a, "translation", "") or "")
        if translation:
            lines.append(
                f"Dialogue: 1,{start},{end},Translation,,0,0,0,,{tags}{translation}\n")
    if surah_title.strip():
        lines.append(
            f"Dialogue: 2,0:00:00.00,{_format_time(total)},Title,,0,0,0,,"
            f"{_escape(surah_title)}\n")
    if watermark_text.strip():
        lines.append(
            f"Dialogue: 3,0:00:00.00,{_format_time(total)},Watermark,,0,0,0,,"
            f"{_escape(watermark_text)}\n")
    output_path.write_text("".join(lines), encoding="utf-8")
    return output_path
