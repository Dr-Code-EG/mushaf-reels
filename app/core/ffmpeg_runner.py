"""Build and run FFmpeg commands for the final video."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional

logger = logging.getLogger(__name__)

ProgressCb = Callable[[str, float, str], Awaitable[None]]


@dataclass
class RenderOptions:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    crf: int = 22
    preset: str = "veryfast"
    audio_bitrate: str = "192k"
    pix_fmt: str = "yuv420p"


def _build_image_chain(
    n_images: int,
    durations: list[float],
    width: int,
    height: int,
    fps: int,
    effects: list[str],
) -> tuple[list[str], str]:
    """Return list of filter_complex parts and the final v label."""
    parts: list[str] = []
    labels: list[str] = []
    for i in range(n_images):
        d = max(1, int(round(durations[i] * fps)))
        eff = effects[i] if i < len(effects) else "ken_burns_in"
        # Pre-scale to oversized image for smooth zoom, then zoompan
        if eff == "ken_burns_in":
            zoom_expr = "min(zoom+0.0008,1.20)"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif eff == "ken_burns_out":
            zoom_expr = "if(eq(on,1),1.20,max(1.001,zoom-0.0008))"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif eff == "pan_right":
            zoom_expr = "1.10"
            x_expr = "min(on*4, iw - iw/zoom)"
            y_expr = "ih/2-(ih/zoom/2)"
        elif eff == "pan_left":
            zoom_expr = "1.10"
            x_expr = "max(0, (iw - iw/zoom) - on*4)"
            y_expr = "ih/2-(ih/zoom/2)"
        else:  # static
            zoom_expr = "1.0"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"

        chain = (
            f"[{i}:v]"
            f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
            f"crop={width*2}:{height*2},"
            f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':"
            f"d={d}:s={width}x{height}:fps={fps},"
            f"setsar=1,format=yuv420p"
            f"[v{i}]"
        )
        parts.append(chain)
        labels.append(f"[v{i}]")

    if n_images == 1:
        concat_label = labels[0]
    else:
        concat = "".join(labels) + f"concat=n={n_images}:v=1:a=0[vcat]"
        parts.append(concat)
        concat_label = "[vcat]"
    return parts, concat_label


def _quote_subtitles_path(path: Path) -> str:
    s = str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    return s


def build_command(
    image_paths: list[Path],
    image_durations: list[float],
    image_effects: list[str],
    audio_path: Path,
    ass_path: Path,
    fonts_dir: Path,
    output_path: Path,
    opts: RenderOptions,
    ambient_path: Path | None = None,
    ambient_volume: float = 0.12,
) -> list[str]:
    cmd: list[str] = ["ffmpeg", "-y", "-hide_banner"]
    for p in image_paths:
        cmd += ["-loop", "1", "-i", str(p)]
    cmd += ["-i", str(audio_path)]
    if ambient_path is not None:
        cmd += ["-stream_loop", "-1", "-i", str(ambient_path)]

    parts, vlabel = _build_image_chain(
        n_images=len(image_paths),
        durations=image_durations,
        width=opts.width,
        height=opts.height,
        fps=opts.fps,
        effects=image_effects,
    )

    sub_path = _quote_subtitles_path(ass_path)
    fonts_dir_str = _quote_subtitles_path(fonts_dir)
    sub_filter = (
        f"{vlabel}subtitles=filename='{sub_path}':fontsdir='{fonts_dir_str}'"
        f"[vout]"
    )
    parts.append(sub_filter)

    audio_idx = len(image_paths)
    if ambient_path is not None:
        vol = max(0.0, min(1.0, ambient_volume))
        parts.append(
            f"[{audio_idx}:a]aresample=44100[voice];"
            f"[{audio_idx + 1}:a]aresample=44100,volume={vol:.3f}[ambient];"
            f"[voice][ambient]amix=inputs=2:duration=first:dropout_transition=0[aout]"
        )
        audio_map = "[aout]"
    else:
        audio_map = f"{audio_idx}:a"
    filter_complex = ";".join(parts)

    cmd += [
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", audio_map,
        "-c:v", "libx264",
        "-preset", opts.preset,
        "-crf", str(opts.crf),
        "-pix_fmt", opts.pix_fmt,
        "-r", str(opts.fps),
        "-c:a", "aac",
        "-b:a", opts.audio_bitrate,
        "-shortest",
        "-movflags", "+faststart",
        str(output_path),
    ]
    return cmd


async def run_ffmpeg(
    cmd: list[str],
    total_duration: float,
    progress_cb: Optional[ProgressCb] = None,
) -> int:
    logger.info("ffmpeg: %s", " ".join(shlex.quote(c) for c in cmd))
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    time_re = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
    assert process.stdout is not None
    buf = b""
    while True:
        chunk = await process.stdout.read(4096)
        if not chunk:
            break
        buf += chunk
        # ffmpeg progress updates end with \r, not \n; split on both so
        # progress is reported live instead of all at the end.
        parts = re.split(rb"[\r\n]+", buf)
        buf = parts.pop()
        for raw in parts:
            m = time_re.search(raw.decode("utf-8", errors="replace"))
            if m and progress_cb and total_duration > 0:
                h, mm, ss = m.groups()
                cur = int(h) * 3600 + int(mm) * 60 + float(ss)
                pct = min(1.0, cur / total_duration)
                await progress_cb("render", pct, f"render {pct*100:.0f}%")
    rc = await process.wait()
    return rc


async def concat_audio(audio_files: list[Path], output: Path) -> None:
    """Concatenate audio files into one using the concat demuxer (no re-encode if same codec)."""
    list_file = output.with_suffix(".txt")
    lines = "\n".join(
        "file '" + str(p.resolve()).replace("'", "'\\''") + "'"
        for p in audio_files
    )
    list_file.write_text(lines + "\n", encoding="utf-8")
    cmd = [
        "ffmpeg", "-y", "-hide_banner",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c:a", "aac", "-b:a", "192k",
        str(output),
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    _, err = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Audio concat failed: {err.decode(errors='replace')}")
    try:
        os.remove(list_file)
    except OSError:
        pass
