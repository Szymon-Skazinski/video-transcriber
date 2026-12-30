from __future__ import annotations

import logging
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal

from app.core.ffmpeg_converter import CancelledError, FFmpegError, convert_to_mp3
from app.core.transcriber import TranscriptionError, WhisperTranscriber


log = logging.getLogger("videotranscriber.worker")


@dataclass(frozen=True)
class TaskOptions:
    """Immutable configuration passed from MainWindow to the background worker."""

    input_path: Path
    output_dir: Path
    do_convert_mp3: bool
    mp3_bitrate: str
    do_transcribe: bool
    whisper_model: str
    language: Optional[str]
    output_formats: tuple[str, ...]
    output_stem: Optional[str] = None
    ffmpeg_custom_path: Optional[str] = None


class ProcessingWorker(QThread):
    """
    Runs FFmpeg conversion and/or Whisper transcription in a background thread
    so the PySide6 GUI remains responsive and cancellable.
    """

    status_changed = Signal(str)
    progress_changed = Signal(int)
    segment_ready = Signal(str)
    finished_ok = Signal(list, str)  # (list[str] saved_paths, str plain_text)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        options: TaskOptions,
        transcriber: WhisperTranscriber,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._options = options
        self._transcriber = transcriber
        self._cancel_event = threading.Event()
        self._proc_lock = threading.Lock()
        self._active_proc: Optional[subprocess.Popen] = None

    def _set_active_proc(self, proc: Optional[subprocess.Popen]) -> None:
        with self._proc_lock:
            self._active_proc = proc

    def request_cancel(self) -> None:
        """Thread-safe cancellation trigger called from the UI thread."""
        self._cancel_event.set()
        self.status_changed.emit("Anulowanie zadania…")
        with self._proc_lock:
            proc = self._active_proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass

    def _is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def run(self) -> None:
        opts = self._options
        log.info("Start zadania: %s", opts)
        saved_files: list[str] = []
        plain_text = ""

        # Split progress bar cleanly when both steps are active (FFmpeg is much faster than Whisper)
        both_steps = opts.do_convert_mp3 and opts.do_transcribe
        mp3_weight = 30 if both_steps else 100
        whisper_start = 30 if both_steps else 0
        whisper_span = 70 if both_steps else 100

        try:
            media_for_whisper = opts.input_path
            base_stem = opts.output_stem or opts.input_path.stem

            if opts.do_convert_mp3:
                step_prefix = "Krok 1/2: " if both_steps else ""
                self.status_changed.emit(
                    f"{step_prefix}Konwersja do MP3 ({opts.mp3_bitrate})…"
                )

                mp3_path = opts.output_dir / f"{base_stem}.mp3"

                def on_mp3_progress(pct: int) -> None:
                    if self._is_cancelled():
                        return
                    overall = int(pct * mp3_weight / 100)
                    self.progress_changed.emit(overall)

                convert_to_mp3(
                    input_path=opts.input_path,
                    output_path=mp3_path,
                    bitrate=opts.mp3_bitrate,
                    ffmpeg_path=opts.ffmpeg_custom_path,
                    on_progress=on_mp3_progress,
                    is_cancelled=self._is_cancelled,
                    on_process=self._set_active_proc,
                )

                saved_files.append(str(mp3_path))
                media_for_whisper = mp3_path

            if opts.do_transcribe:
                step_prefix = "Krok 2/2: " if both_steps else ""

                def on_whisper_status(msg: str) -> None:
                    if self._is_cancelled():
                        return
                    self.status_changed.emit(f"{step_prefix}{msg}")

                def on_whisper_progress(pct: int) -> None:
                    if self._is_cancelled():
                        return
                    overall = whisper_start + int(pct * whisper_span / 100)
                    self.progress_changed.emit(min(100, overall))

                def on_whisper_segment(text: str) -> None:
                    if self._is_cancelled():
                        return
                    self.segment_ready.emit(text)

                result = self._transcriber.transcribe(
                    media_path=media_for_whisper,
                    output_dir=opts.output_dir,
                    base_stem=base_stem,
                    model_size=opts.whisper_model,
                    language=opts.language,
                    output_formats=opts.output_formats,
                    on_status=on_whisper_status,
                    on_progress=on_whisper_progress,
                    on_segment=on_whisper_segment,
                    is_cancelled=self._is_cancelled,
                )

                saved_files.extend(str(p) for p in result.saved_files)
                plain_text = result.plain_text

            self.progress_changed.emit(100)
            log.info("Zakończono pomyślnie: %s", saved_files)
            self.status_changed.emit("Zakończono pomyślnie.")
            self.finished_ok.emit(saved_files, plain_text)

        except CancelledError:
            log.warning("Zadanie anulowane")
            self.status_changed.emit("Zadanie zostało anulowane.")
            self.cancelled.emit()
        except (FFmpegError, TranscriptionError) as exc:
            log.error("Błąd przetwarzania: %s", exc)
            self.status_changed.emit("Wystąpił błąd podczas przetwarzania.")
            self.failed.emit(str(exc))
        except Exception as exc:
            log.exception("Nieoczekiwany błąd")
            self.status_changed.emit("Nieoczekiwany błąd.")
            self.failed.emit(f"Nieoczekiwany błąd aplikacji:\n{exc}")
