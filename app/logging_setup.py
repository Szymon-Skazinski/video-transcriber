from __future__ import annotations

import logging
import logging.handlers
import platform
import sys
from collections import deque
from importlib import metadata
from pathlib import Path
from typing import Deque

from PySide6.QtCore import QObject, Signal

LOGGER_NAME = "videotranscriber"
_MAX_MEMORY_LINES = 5000
_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

_memory_buffer: Deque[str] = deque(maxlen=_MAX_MEMORY_LINES)


class _LogSignalEmitter(QObject):
    message = Signal(str)


class QtLogHandler(logging.Handler):
    """Stores formatted records in memory and forwards them to the GUI via a Qt signal."""

    def __init__(self) -> None:
        super().__init__()
        self.emitter = _LogSignalEmitter()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record)
        except Exception:
            self.handleError(record)
            return
        _memory_buffer.append(text)
        self.emitter.message.emit(text)


_qt_handler: QtLogHandler | None = None
_log_file: Path | None = None


def get_log_dir() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Logs" / "VideoTranscriber"
    elif sys.platform == "win32":
        base = Path.home() / "AppData" / "Local" / "VideoTranscriber" / "Logs"
    else:
        base = Path.home() / ".local" / "state" / "video-transcriber" / "logs"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _package_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "nie zainstalowano"


def environment_report() -> str:
    packages = ["PySide6", "faster-whisper", "ctranslate2", "av", "huggingface-hub"]
    lines = [
        f"System: {platform.platform()}",
        f"Python: {sys.version.split()[0]} ({'frozen .app' if getattr(sys, 'frozen', False) else 'source'})",
    ]
    lines += [f"{p}: {_package_version(p)}" for p in packages]
    return "\n".join(lines)


def setup_logging() -> QtLogHandler:
    """Configure app-wide logging: rotating file + in-memory/GUI handler. Safe to call once."""
    global _qt_handler, _log_file
    if _qt_handler is not None:
        return _qt_handler

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(_FORMAT)

    _log_file = get_log_dir() / "video-transcriber.log"
    file_handler = logging.handlers.RotatingFileHandler(
        _log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    _qt_handler = QtLogHandler()
    _qt_handler.setFormatter(formatter)
    logger.addHandler(_qt_handler)

    def _excepthook(exc_type, exc, tb) -> None:
        logger.critical("Nieobsłużony wyjątek", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _excepthook

    logger.info("=== Start aplikacji ===\n%s", environment_report())
    return _qt_handler


def get_memory_log_text() -> str:
    return "\n".join(_memory_buffer)


def clear_memory_log() -> None:
    _memory_buffer.clear()


def get_log_file() -> Path | None:
    return _log_file
