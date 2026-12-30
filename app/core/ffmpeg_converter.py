from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional


log = logging.getLogger("videotranscriber.ffmpeg")


class FFmpegError(RuntimeError):
    """Raised when FFmpeg is missing or conversion fails."""


class CancelledError(RuntimeError):
    """Raised when the user cancels an active task."""


_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def _subprocess_flags() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def find_ffmpeg(custom_path: Optional[str] = None) -> Optional[str]:
    """
    Locate the ffmpeg binary across macOS (Homebrew Apple Silicon / Intel, MacPorts),
    PyInstaller .app bundles, system PATH, and common Windows locations.
    """
    candidates: list[Path] = []

    if custom_path:
        p = Path(custom_path).expanduser()
        if p.is_file():
            return str(p)

    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"

    # 1. Check inside PyInstaller bundle (_MEIPASS) or alongside frozen executable
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / exe_name)
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir / exe_name)
        # macOS .app/Contents/Resources
        candidates.append(exe_dir.parent / "Resources" / exe_name)

    # 2. System PATH
    which_hit = shutil.which("ffmpeg")
    if which_hit:
        return which_hit

    # 3. Standard macOS locations (Finder-launched .app bundles do not inherit shell PATH)
    if sys.platform == "darwin":
        candidates.extend(
            [
                Path("/opt/homebrew/bin/ffmpeg"),  # Apple Silicon Homebrew
                Path("/usr/local/bin/ffmpeg"),     # Intel Mac Homebrew
                Path("/opt/local/bin/ffmpeg"),     # MacPorts
            ]
        )
    elif sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            candidates.append(
                Path(local_app_data) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"
            )
        candidates.extend(
            [
                Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
                Path(r"C:\ProgramData\chocolatey\bin\ffmpeg.exe"),
            ]
        )

    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)

    return None


def probe_duration_seconds(ffmpeg_bin: str, input_path: Path) -> Optional[float]:
    """Extract total media duration in seconds using `ffmpeg -i` stderr output."""
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-i", str(input_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_subprocess_flags(),
            timeout=15,
        )
    except Exception:
        return None

    match = _DURATION_RE.search(proc.stderr or "")
    if not match:
        return None

    hours = int(match.group(1))
    minutes = int(match.group(2))
    seconds = float(match.group(3))
    total = hours * 3600 + minutes * 60 + seconds
    return total if total > 0 else None


def _safe_unlink(path: Path) -> None:
    try:
        if path.exists():
            path.unlink(missing_ok=True)
    except OSError:
        log.warning("Nie udało się usunąć częściowego pliku: %s", path)


def _terminate_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)
    except OSError:
        pass


def convert_to_mp3(
    input_path: Path,
    output_path: Path,
    bitrate: str = "192k",
    ffmpeg_path: Optional[str] = None,
    on_progress: Optional[Callable[[int], None]] = None,
    is_cancelled: Optional[Callable[[], bool]] = None,
    on_process: Optional[Callable[[Optional[subprocess.Popen]], None]] = None,
) -> Path:
    """
    Convert a video/audio file to MP3 using FFmpeg, reporting 0-100% progress.
    """
    ffmpeg_bin = find_ffmpeg(ffmpeg_path)
    if not ffmpeg_bin:
        raise FFmpegError(
            "Nie znaleziono programu FFmpeg. Na macOS zainstaluj go poleceniem:\n"
            "brew install ffmpeg\n"
            "lub wskaż plik wykonywalny ffmpeg ręcznie w oknie aplikacji."
        )

    if not input_path.is_file():
        raise FFmpegError(f"Plik wejściowy nie istnieje: {input_path}")

    if is_cancelled and is_cancelled():
        raise CancelledError("Konwersja została anulowana przez użytkownika.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    total_duration = probe_duration_seconds(ffmpeg_bin, input_path)

    if is_cancelled and is_cancelled():
        raise CancelledError("Konwersja została anulowana przez użytkownika.")

    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_path),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-b:a",
        bitrate,
        "-progress",
        "pipe:1",
        "-nostats",
        str(output_path),
    ]

    log.info("Uruchamianie FFmpeg: %s", " ".join(cmd))
    if on_progress:
        on_progress(0)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=_subprocess_flags(),
    )
    if on_process:
        on_process(proc)

    try:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            if is_cancelled and is_cancelled():
                _terminate_process(proc)
                _safe_unlink(output_path)
                raise CancelledError("Konwersja została anulowana przez użytkownika.")

            line = raw_line.strip()
            if total_duration and line.startswith("out_time_us="):
                val = line.split("=", 1)[1].strip()
                if val.lstrip("-").isdigit():
                    elapsed_sec = max(0.0, int(val) / 1_000_000.0)
                    pct = min(99, int((elapsed_sec / total_duration) * 100))
                    if on_progress:
                        on_progress(pct)
            elif line == "progress=end":
                if on_progress:
                    on_progress(100)

        stderr_output = proc.stderr.read() if proc.stderr else ""
        return_code = proc.wait()
    except CancelledError:
        raise
    except Exception as exc:
        _terminate_process(proc)
        _safe_unlink(output_path)
        if is_cancelled and is_cancelled():
            raise CancelledError("Konwersja została anulowana przez użytkownika.") from exc
        raise FFmpegError(f"Błąd podczas uruchamiania FFmpeg: {exc}") from exc
    finally:
        if on_process:
            on_process(None)

    if is_cancelled and is_cancelled():
        _safe_unlink(output_path)
        raise CancelledError("Konwersja została anulowana przez użytkownika.")

    if return_code != 0:
        _safe_unlink(output_path)
        details = stderr_output.strip() or f"kod wyjścia {return_code}"
        log.error("FFmpeg zakończył się kodem %s: %s", return_code, details)
        raise FFmpegError(f"Konwersja FFmpeg nie powiodła się:\n{details}")

    log.info("Konwersja zakończona: %s", output_path)
    if on_progress:
        on_progress(100)

    return output_path
