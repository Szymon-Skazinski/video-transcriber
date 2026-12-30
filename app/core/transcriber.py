from __future__ import annotations

import ctypes
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence

from app.core.ffmpeg_converter import CancelledError


log = logging.getLogger("videotranscriber.whisper")


class TranscriptionError(RuntimeError):
    """Raised when Whisper model loading or transcription fails."""


@dataclass(frozen=True)
class TranscriptSegment:
    index: int
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    segments: list[TranscriptSegment]
    detected_language: str
    duration: float
    saved_files: list[Path]
    plain_text: str


WHISPER_MODELS: list[tuple[str, str]] = [
    ("tiny", "tiny – najszybszy, mniejsza dokładność (~75 MB)"),
    ("base", "base – szybki, podstawowa dokładność (~145 MB)"),
    ("small", "small – zalecany balans jakości i szybkości (~465 MB)"),
    ("medium", "medium – wysoka dokładność, wolniejszy (~1.5 GB)"),
    ("large-v3-turbo", "large-v3-turbo – najwyższa jakość (~1.6 GB)"),
]

SUPPORTED_LANGUAGES: list[tuple[Optional[str], str]] = [
    ("pl", "Polski (pl)"),
    (None, "Wykryj automatycznie"),
    ("en", "Angielski (en)"),
    ("de", "Niemiecki (de)"),
    ("uk", "Ukraiński (uk)"),
    ("fr", "Francuski (fr)"),
    ("es", "Hiszpański (es)"),
]


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds as SubRip timestamp HH:MM:SS,mmm without rounding overflow."""
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def format_short_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS or HH:MM:SS for live UI preview."""
    total_sec = max(0, int(seconds))
    hours, rem = divmod(total_sec, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def build_txt(segments: Sequence[TranscriptSegment]) -> str:
    lines = [seg.text.strip() for seg in segments if seg.text.strip()]
    return "\n".join(lines) + ("\n" if lines else "")


def build_srt(segments: Sequence[TranscriptSegment]) -> str:
    blocks: list[str] = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        srt_index = len(blocks) + 1
        start_ts = format_srt_timestamp(seg.start)
        end_ts = format_srt_timestamp(max(seg.end, seg.start + 0.05))
        blocks.append(f"{srt_index}\n{start_ts} --> {end_ts}\n{text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def _cuda_runtime_available() -> bool:
    """Verify CUDA 12 cuBLAS runtime library is loadable before selecting GPU."""
    lib_name = "cublas64_12.dll" if sys.platform == "win32" else "libcublas.so.12"
    try:
        ctypes.CDLL(lib_name)
        return True
    except OSError:
        return False


def _detect_device_and_compute() -> tuple[str, str]:
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            if _cuda_runtime_available():
                return "cuda", "float16"
            log.warning(
                "Wykryto GPU CUDA, ale brak biblioteki cuBLAS 12 (np. cublas64_12.dll) — "
                "przełączam na CPU (int8)."
            )
    except Exception:
        pass
    # Optimal for Apple Silicon (M1/M2/M3/M4) and x86 CPUs
    return "cpu", "int8"


class WhisperTranscriber:
    """Manages local faster-whisper model caching and streaming transcription."""

    def __init__(self) -> None:
        self._cached_key: Optional[tuple[str, str, str]] = None
        self._cached_model = None

    def _get_model(
        self,
        model_size: str,
        on_status: Optional[Callable[[str], None]] = None,
    ):
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise TranscriptionError(
                "Brak biblioteki 'faster-whisper'. Zainstaluj zależności:\n"
                "pip install -r requirements.txt"
            ) from exc

        device, compute_type = _detect_device_and_compute()
        cache_key = (model_size, device, compute_type)

        if self._cached_model is not None and self._cached_key == cache_key:
            return self._cached_model

        log.info("Ładowanie modelu %s (%s/%s)", model_size, device, compute_type)
        if on_status:
            on_status(
                f"Ładowanie modelu Whisper '{model_size}' ({device}/{compute_type})… "
                "Przy pierwszym użyciu model zostanie pobrany automatycznie."
            )

        try:
            model = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
            )
        except Exception as exc:
            log.exception("Błąd ładowania modelu Whisper")
            raise TranscriptionError(
                f"Nie udało się załadować modelu Whisper '{model_size}':\n{exc}"
            ) from exc

        self._cached_key = cache_key
        self._cached_model = model
        return model

    def transcribe(
        self,
        media_path: Path,
        output_dir: Path,
        base_stem: str,
        model_size: str = "small",
        language: Optional[str] = "pl",
        output_formats: Sequence[str] = ("txt",),
        on_status: Optional[Callable[[str], None]] = None,
        on_progress: Optional[Callable[[int], None]] = None,
        on_segment: Optional[Callable[[str], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> TranscriptionResult:
        if not media_path.is_file():
            raise TranscriptionError(f"Plik audio/wideo nie istnieje: {media_path}")

        if is_cancelled and is_cancelled():
            raise CancelledError("Transkrypcja została anulowana.")

        model = self._get_model(model_size, on_status=on_status)

        if is_cancelled and is_cancelled():
            raise CancelledError("Transkrypcja została anulowana.")

        if on_status:
            on_status(f"Rozpoczynanie transkrypcji pliku: {media_path.name}…")
        if on_progress:
            on_progress(0)

        try:
            segments_iter, info = model.transcribe(
                str(media_path),
                language=language,
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )

            if is_cancelled and is_cancelled():
                raise CancelledError("Transkrypcja została anulowana przez użytkownika.")

            total_duration = float(getattr(info, "duration", 0.0) or 0.0)
            detected_lang = getattr(info, "language", language or "auto")

            collected: list[TranscriptSegment] = []
            for idx, seg in enumerate(segments_iter, start=1):
                if is_cancelled and is_cancelled():
                    raise CancelledError("Transkrypcja została anulowana przez użytkownika.")

                clean_text = seg.text.strip()
                item = TranscriptSegment(
                    index=idx,
                    start=float(seg.start),
                    end=float(seg.end),
                    text=clean_text,
                )
                collected.append(item)

                if clean_text and on_segment:
                    ts = (
                        f"[{format_short_timestamp(item.start)} -> "
                        f"{format_short_timestamp(item.end)}]"
                    )
                    on_segment(f"{ts}  {clean_text}")

                if total_duration > 0 and on_progress:
                    pct = min(99, int((item.end / total_duration) * 100))
                    on_progress(pct)

        except CancelledError:
            raise
        except Exception as exc:
            log.exception("Błąd transkrypcji")
            raise TranscriptionError(f"Błąd podczas transkrypcji Whisper:\n{exc}") from exc

        output_dir.mkdir(parents=True, exist_ok=True)
        saved_files: list[Path] = []
        plain_text = build_txt(collected)

        if "txt" in output_formats:
            txt_path = output_dir / f"{base_stem}.txt"
            txt_path.write_text(plain_text, encoding="utf-8")
            saved_files.append(txt_path)

        if "srt" in output_formats:
            srt_path = output_dir / f"{base_stem}.srt"
            srt_path.write_text(build_srt(collected), encoding="utf-8")
            saved_files.append(srt_path)

        if on_progress:
            on_progress(100)

        return TranscriptionResult(
            segments=collected,
            detected_language=detected_lang,
            duration=total_duration,
            saved_files=saved_files,
            plain_text=plain_text,
        )
