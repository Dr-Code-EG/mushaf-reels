#!/usr/bin/env python3
"""MushafReels one-click launcher.

Double-click start.bat (Windows) / start.command (macOS) / start.sh
(Linux), or run:  python run.py

It creates a virtual environment, installs the Python requirements,
makes sure ffmpeg/ffprobe are available (downloading static builds
into the venv when the system has none), starts the local web server
and opens the dashboard in your browser. Nothing is installed
system-wide and no admin rights are needed.

Options:
  --lan          also reachable from other devices on your Wi-Fi
                 (open the printed http://192.168.x.x:8765 on your phone)
  --port N       port to use (default 8765, auto-increments if busy)
  --no-browser   do not open the browser automatically
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
IS_WINDOWS = os.name == "nt"
IS_TERMUX = "com.termux" in os.environ.get("PREFIX", "")


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")


def say(msg: str) -> None:
    print(f"  {msg}", flush=True)


def ensure_venv() -> Path:
    py = venv_python()
    if py.exists():
        return py
    say("إنشاء بيئة بايثون محلية (.venv) ...")
    subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    if not py.exists():
        raise SystemExit("تعذر إنشاء البيئة الافتراضية. تأكد أن Python 3.10+ مثبت.")
    return py


def ensure_requirements(py: Path) -> None:
    req = ROOT / "requirements.txt"
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    marker = VENV / ".mushaf-deps-hash"
    if marker.exists() and marker.read_text().strip() == digest:
        return
    say("تثبيت المتطلبات (أول مرة فقط، قد يستغرق دقيقة) ...")
    subprocess.run([str(py), "-m", "pip", "install", "--upgrade", "pip",
                    "-q"], check=False)
    subprocess.run([str(py), "-m", "pip", "install", "-r", str(req)],
                   check=True)
    marker.write_text(digest)


def ensure_ffmpeg(py: Path, env: dict) -> None:
    if shutil.which("ffmpeg", path=env.get("PATH")) and \
            shutil.which("ffprobe", path=env.get("PATH")):
        return
    if IS_TERMUX:
        raise SystemExit(
            "FFmpeg غير مثبت. على Termux شغّل:  pkg install -y ffmpeg\n"
            "ثم شغّل الأداة مرة أخرى.")
    say("FFmpeg غير موجود على الجهاز، تنزيل نسخة محلية داخل المشروع ...")
    subprocess.run([str(py), "-m", "pip", "install", "static-ffmpeg"],
                   check=False)
    code = (
        "from static_ffmpeg.run import "
        "get_or_fetch_platform_executables_else_raise as fetch\n"
        "ffmpeg, ffprobe = fetch()\n"
        "print(ffmpeg)\nprint(ffprobe)\n"
    )
    out = subprocess.run([str(py), "-c", code], capture_output=True,
                         text=True)
    paths = [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    if out.returncode != 0 or len(paths) < 2:
        raise SystemExit(
            "تعذر تجهيز FFmpeg تلقائيًا. ثبّته يدويًا ثم أعد التشغيل:\n"
            "  Windows: winget install Gyan.FFmpeg\n"
            "  macOS:   brew install ffmpeg\n"
            "  Linux:   sudo apt install ffmpeg")
    bin_dir = str(Path(paths[0]).parent)
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
    say("تم تجهيز FFmpeg محليًا ✓")


def free_port(start: int) -> int:
    for port in range(start, start + 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit(f"لا يوجد منفذ متاح بدءًا من {start}")


def lan_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def wait_healthy(port: int, proc: subprocess.Popen, timeout=60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/healthz", timeout=2) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="MushafReels launcher")
    ap.add_argument("--lan", action="store_true",
                    help="reachable from other devices on the same Wi-Fi")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        raise SystemExit("MushafReels يحتاج Python 3.10 أو أحدث: "
                         "https://www.python.org/downloads/")
    print("\n  🌿 MushafReels — صانع الفيديوهات القرآنية\n")
    py = ensure_venv()
    ensure_requirements(py)

    env = dict(os.environ)
    ensure_ffmpeg(py, env)
    port = free_port(args.port)
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    env["MUSHAF_REELS_HOST"] = host
    env["MUSHAF_REELS_PORT"] = str(port)

    proc = subprocess.Popen([str(py), "-m", "app.main"], cwd=ROOT, env=env)
    try:
        if not wait_healthy(port, proc):
            raise SystemExit("الخادم لم يبدأ. راجع الرسائل أعلاه.")
        url = f"http://127.0.0.1:{port}"
        say(f"جاهز ✓ افتح في المتصفح: {url}")
        if args.lan and (ip := lan_ip()):
            say(f"من الموبايل على نفس الواي فاي: http://{ip}:{port}")
        say("لإيقاف الأداة اضغط Ctrl+C")
        if not args.no_browser:
            webbrowser.open(url)
        proc.wait()
    except KeyboardInterrupt:
        say("إيقاف ...")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
