from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDragLeaveEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.ffmpeg_converter import find_ffmpeg
from app.core.transcriber import (
    SUPPORTED_LANGUAGES,
    WHISPER_MODELS,
    WhisperTranscriber,
)
from app.logging_setup import (
    QtLogHandler,
    clear_memory_log,
    environment_report,
    get_log_dir,
    get_memory_log_text,
)
from app.ui.worker import ProcessingWorker, TaskOptions

SUPPORTED_MEDIA_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".webm",
    ".m4v",
    ".flv",
    ".wmv",
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".flac",
}

FILE_DIALOG_FILTER = (
    "Pliki wideo i audio (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.flv *.wmv "
    "*.mp3 *.wav *.m4a *.ogg *.flac);;Wszystkie pliki (*.*)"
)


def _sanitize_output_stem(raw: str) -> str:
    """Remove characters disallowed in filenames on Windows/macOS and trim edges."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", raw).strip().strip(".")
    return cleaned


def _format_file_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def _open_folder_in_file_manager(folder: Path) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    elif sys.platform == "win32":
        os.startfile(str(folder))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(folder)])


class DropZoneFrame(QFrame):
    """Drag-and-drop area accepting local video/audio files."""

    file_dropped = Signal(Path)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(88)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setProperty("dragActive", False)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(4)
        layout.setContentsMargins(16, 14, 16, 14)

        self.primary_label = QLabel("Przeciągnij plik wideo lub audio tutaj")
        self.primary_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.primary_label.setStyleSheet(
            "font-weight: 600; font-size: 13px; color: #1F2937; background: transparent;"
        )

        self.secondary_label = QLabel(
            "Obsługiwane formaty: MP4, MOV, MKV, AVI, WEBM, MP3, WAV, M4A"
        )
        self.secondary_label.setObjectName("MutedLabel")
        self.secondary_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.primary_label)
        layout.addWidget(self.secondary_label)

    def set_selected_file(self, path: Optional[Path]) -> None:
        if path is None:
            self.primary_label.setText("Przeciągnij plik wideo lub audio tutaj")
            self.secondary_label.setText(
                "Obsługiwane formaty: MP4, MOV, MKV, AVI, WEBM, MP3, WAV, M4A"
            )
            return

        size_info = ""
        if path.is_file():
            size_info = f" ({_format_file_size(path.stat().st_size)})"
        self.primary_label.setText(f"{path.name}{size_info}")
        self.secondary_label.setText(str(path.parent))

    def _set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    candidate = Path(url.toLocalFile())
                    if candidate.suffix.lower() in SUPPORTED_MEDIA_EXTENSIONS:
                        event.acceptProposedAction()
                        self._set_drag_active(True)
                        return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_active(False)
        for url in event.mimeData().urls():
            if url.isLocalFile():
                candidate = Path(url.toLocalFile())
                if candidate.suffix.lower() in SUPPORTED_MEDIA_EXTENSIONS:
                    self.file_dropped.emit(candidate)
                    event.acceptProposedAction()
                    return
        event.ignore()


class MainWindow(QMainWindow):
    """Main application window for FFmpeg MP3 conversion and Whisper transcription."""

    def __init__(self, log_handler: Optional[QtLogHandler] = None) -> None:
        super().__init__()
        self._log_handler = log_handler
        self.setWindowTitle("Video Transcriber – FFmpeg & Whisper")
        self.setMinimumSize(720, 780)
        self.resize(780, 860)

        self._selected_file: Optional[Path] = None
        self._custom_output_dir: Optional[Path] = None
        self._custom_ffmpeg_path: Optional[str] = None
        self._last_output_dir: Optional[Path] = None
        self._last_plain_text: str = ""

        # Keep WhisperTranscriber across runs so the loaded model stays cached
        self._transcriber = WhisperTranscriber()
        self._worker: Optional[ProcessingWorker] = None

        self._build_ui()
        self._refresh_ffmpeg_status()
        self._update_controls_state()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        root.addLayout(self._build_header())

        self.main_tabs = QTabWidget()
        work_page = QWidget()
        work_layout = QVBoxLayout(work_page)
        work_layout.setContentsMargins(12, 12, 12, 12)
        work_layout.setSpacing(14)
        work_layout.addWidget(self._build_source_tabs())
        work_layout.addWidget(self._build_tasks_card())
        work_layout.addWidget(self._build_progress_card(), stretch=1)

        work_scroll = QScrollArea()
        work_scroll.setWidgetResizable(True)
        work_scroll.setFrameShape(QFrame.Shape.NoFrame)
        work_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        work_scroll.setWidget(work_page)

        self.main_tabs.addTab(work_scroll, "Przetwarzanie")
        self.main_tabs.addTab(self._build_logs_tab(), "Logi")
        root.addWidget(self.main_tabs, stretch=1)

    def _build_logs_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        row = QHBoxLayout()
        export_btn = QPushButton("Eksportuj logi…")
        export_btn.setObjectName("PrimaryButton")
        export_btn.clicked.connect(self._export_logs)
        copy_btn = QPushButton("Kopiuj")
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(self.log_view.toPlainText())
        )
        clear_btn = QPushButton("Wyczyść")
        clear_btn.clicked.connect(self._clear_logs)
        folder_btn = QPushButton("Otwórz folder logów")
        folder_btn.clicked.connect(lambda: _open_folder_in_file_manager(get_log_dir()))
        row.addWidget(export_btn)
        row.addWidget(copy_btn)
        row.addWidget(clear_btn)
        row.addStretch()
        row.addWidget(folder_btn)
        layout.addLayout(row)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("TranscriptPreview")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        self.log_view.setPlainText(get_memory_log_text())
        layout.addWidget(self.log_view, stretch=1)

        if self._log_handler is not None:
            self._log_handler.emitter.message.connect(self.log_view.appendPlainText)
        return page

    def _export_logs(self) -> None:
        default_name = f"video-transcriber-logs-{datetime.now():%Y%m%d-%H%M%S}.txt"
        target, _ = QFileDialog.getSaveFileName(
            self, "Eksportuj logi", str(Path.home() / default_name), "Pliki tekstowe (*.txt)"
        )
        if not target:
            return
        content = (
            "=== Środowisko ===\n"
            + environment_report()
            + "\n\n=== Logi ===\n"
            + get_memory_log_text()
            + "\n"
        )
        try:
            Path(target).write_text(content, encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Błąd eksportu", str(exc))
            return
        self.status_label.setText(f"Wyeksportowano logi: {target}")

    def _clear_logs(self) -> None:
        clear_memory_log()
        self.log_view.clear()

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        title = QLabel("Video Transcriber")
        title.setObjectName("AppTitle")
        subtitle = QLabel("Konwersja wideo na MP3 (FFmpeg) i lokalna transkrypcja (Whisper)")
        subtitle.setObjectName("AppSubtitle")

        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        row.addLayout(title_col, stretch=1)

        self.ffmpeg_badge = QLabel()
        self.ffmpeg_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.ffmpeg_badge)

        self.ffmpeg_pick_btn = QPushButton("Wskaż ffmpeg…")
        self.ffmpeg_pick_btn.setToolTip(
            "Wybierz ręcznie plik wykonywalny ffmpeg, jeśli nie został wykryty automatycznie."
        )
        self.ffmpeg_pick_btn.clicked.connect(self._choose_custom_ffmpeg)
        row.addWidget(self.ffmpeg_pick_btn)

        return row

    def _build_source_tabs(self) -> QTabWidget:
        self.source_tabs = QTabWidget()
        self.source_tabs.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        # Tab 1: Local file
        local_tab = QWidget()
        local_layout = QVBoxLayout(local_tab)
        local_layout.setContentsMargins(16, 16, 16, 16)
        local_layout.setSpacing(12)

        self.drop_zone = DropZoneFrame()
        self.drop_zone.file_dropped.connect(self._set_input_file)
        local_layout.addWidget(self.drop_zone)

        file_btn_row = QHBoxLayout()
        self.choose_file_btn = QPushButton("Wybierz plik wideo / audio…")
        self.choose_file_btn.clicked.connect(self._choose_input_file)
        file_btn_row.addWidget(self.choose_file_btn)
        file_btn_row.addStretch()
        local_layout.addLayout(file_btn_row)

        form_grid = QGridLayout()
        form_grid.setHorizontalSpacing(8)
        form_grid.setVerticalSpacing(8)

        out_label = QLabel("Folder zapisu:")
        out_label.setObjectName("MutedLabel")
        self.output_dir_edit = QLineEdit()
        self.output_dir_edit.setReadOnly(True)
        self.output_dir_edit.setPlaceholderText("Domyślnie: ten sam folder co plik źródłowy")

        self.choose_out_btn = QPushButton("Zmień…")
        self.choose_out_btn.clicked.connect(self._choose_output_dir)

        self.reset_out_btn = QPushButton("Domyślny")
        self.reset_out_btn.clicked.connect(self._reset_output_dir)

        name_label = QLabel("Nazwa pliku:")
        name_label.setObjectName("MutedLabel")
        self.output_name_edit = QLineEdit()
        self.output_name_edit.setPlaceholderText(
            "Domyślnie: taka jak plik źródłowy (bez rozszerzenia)"
        )
        self.output_name_edit.setToolTip(
            "Opcjonalna wspólna nazwa dla plików wynikowych (.mp3, .txt, .srt) bez rozszerzenia."
        )
        self.reset_name_btn = QPushButton("Domyślna")
        self.reset_name_btn.clicked.connect(self.output_name_edit.clear)

        form_grid.addWidget(out_label, 0, 0)
        form_grid.addWidget(self.output_dir_edit, 0, 1)
        form_grid.addWidget(self.choose_out_btn, 0, 2)
        form_grid.addWidget(self.reset_out_btn, 0, 3)

        form_grid.addWidget(name_label, 1, 0)
        form_grid.addWidget(self.output_name_edit, 1, 1, 1, 2)
        form_grid.addWidget(self.reset_name_btn, 1, 3)
        form_grid.setColumnStretch(1, 1)
        local_layout.addLayout(form_grid)

        self.source_tabs.addTab(local_tab, "Plik z dysku")

        # Tab 2: Stage 2 placeholder (URL download after login)
        url_tab = QWidget()
        url_layout = QVBoxLayout(url_tab)
        url_layout.setContentsMargins(16, 16, 16, 16)
        url_layout.setSpacing(10)

        url_hint = QLabel(
            "Moduł przygotowany pod Etap 2: pobieranie materiału wideo bezpośrednio z linku "
            "ze strony wymagającej logowania i automatyczne przekazanie pliku do FFmpeg / Whisper."
        )
        url_hint.setWordWrap(True)
        url_hint.setObjectName("MutedLabel")

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://twoja-strona.pl/lekcja/123 (dostępne w Etapie 2)")
        self.url_input.setEnabled(False)

        login_btn = QPushButton("Konfiguruj logowanie do strony (Etap 2)")
        login_btn.setEnabled(False)

        url_layout.addWidget(url_hint)
        url_layout.addWidget(self.url_input)
        url_layout.addWidget(login_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        url_layout.addStretch()

        self.source_tabs.addTab(url_tab, "Pobierz z linku (Etap 2)")
        return self.source_tabs

    def _build_tasks_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)

        section_title = QLabel("Zadania do wykonania")
        section_title.setObjectName("SectionTitle")
        layout.addWidget(section_title)

        # Checkbox 1: FFmpeg MP3 conversion
        mp3_row = QHBoxLayout()
        mp3_row.setSpacing(12)

        self.convert_cb = QCheckBox("Konwersja wideo na MP3 (FFmpeg)")
        self.convert_cb.setChecked(True)
        self.convert_cb.toggled.connect(self._update_controls_state)

        bitrate_label = QLabel("Jakość MP3:")
        bitrate_label.setObjectName("MutedLabel")

        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItem("128 kbps (mniejszy plik)", "128k")
        self.bitrate_combo.addItem("192 kbps (zalecane)", "192k")
        self.bitrate_combo.addItem("256 kbps (wysoka)", "256k")
        self.bitrate_combo.addItem("320 kbps (maksymalna)", "320k")
        self.bitrate_combo.setCurrentIndex(1)

        mp3_row.addWidget(self.convert_cb)
        mp3_row.addStretch()
        mp3_row.addWidget(bitrate_label)
        mp3_row.addWidget(self.bitrate_combo)
        layout.addLayout(mp3_row)

        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #E5E7EB; background-color: #E5E7EB; max-height: 1px;")
        layout.addWidget(divider)

        # Checkbox 2: Whisper transcription
        self.transcribe_cb = QCheckBox("Transkrypcja audio (lokalny Whisper)")
        self.transcribe_cb.setChecked(True)
        self.transcribe_cb.toggled.connect(self._update_controls_state)
        layout.addWidget(self.transcribe_cb)

        whisper_grid = QGridLayout()
        whisper_grid.setHorizontalSpacing(12)
        whisper_grid.setVerticalSpacing(8)

        model_lbl = QLabel("Model Whisper:")
        model_lbl.setObjectName("MutedLabel")
        self.model_combo = QComboBox()
        for code, desc in WHISPER_MODELS:
            self.model_combo.addItem(desc, code)
        self.model_combo.setCurrentIndex(2)  # "small" recommended balance

        lang_lbl = QLabel("Język nagrania:")
        lang_lbl.setObjectName("MutedLabel")
        self.lang_combo = QComboBox()
        for code, label in SUPPORTED_LANGUAGES:
            self.lang_combo.addItem(label, code)

        fmt_lbl = QLabel("Format zapisu:")
        fmt_lbl.setObjectName("MutedLabel")
        self.format_combo = QComboBox()
        self.format_combo.addItem("Tekst (.txt)", ("txt",))
        self.format_combo.addItem("Napisy z czasem (.srt)", ("srt",))
        self.format_combo.addItem("Oba formaty (.txt + .srt)", ("txt", "srt"))

        whisper_grid.addWidget(model_lbl, 0, 0)
        whisper_grid.addWidget(self.model_combo, 0, 1, 1, 3)
        whisper_grid.addWidget(lang_lbl, 1, 0)
        whisper_grid.addWidget(self.lang_combo, 1, 1)
        whisper_grid.addWidget(fmt_lbl, 1, 2)
        whisper_grid.addWidget(self.format_combo, 1, 3)
        whisper_grid.setColumnStretch(1, 1)
        whisper_grid.setColumnStretch(3, 1)

        layout.addLayout(whisper_grid)
        return card

    def _build_progress_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)

        self.start_btn = QPushButton("Rozpocznij")
        self.start_btn.setObjectName("PrimaryButton")
        self.start_btn.clicked.connect(self._start_processing)

        self.cancel_btn = QPushButton("Anuluj")
        self.cancel_btn.setObjectName("CancelButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel_processing)

        self.copy_btn = QPushButton("Kopiuj tekst")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self._copy_transcript)

        self.open_folder_btn = QPushButton("Otwórz folder")
        self.open_folder_btn.setEnabled(False)
        self.open_folder_btn.clicked.connect(self._open_last_output_folder)

        action_row.addWidget(self.start_btn)
        action_row.addWidget(self.cancel_btn)
        action_row.addStretch()
        action_row.addWidget(self.copy_btn)
        action_row.addWidget(self.open_folder_btn)
        layout.addLayout(action_row)

        self.status_label = QLabel("Wybierz plik wideo lub audio, aby rozpocząć.")
        self.status_label.setObjectName("MutedLabel")
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setObjectName("TranscriptPreview")
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setMinimumHeight(110)
        self.preview_edit.setPlaceholderText(
            "Tutaj pojawi się podgląd transkrypcji na żywo oraz lista zapisanych plików…"
        )
        layout.addWidget(self.preview_edit, stretch=1)

        return card

    def _refresh_ffmpeg_status(self) -> None:
        detected = find_ffmpeg(self._custom_ffmpeg_path)
        if detected:
            self.ffmpeg_badge.setObjectName("StatusOk")
            self.ffmpeg_badge.setText("FFmpeg: OK")
            self.ffmpeg_badge.setToolTip(f"Wykryto: {detected}")
        else:
            self.ffmpeg_badge.setObjectName("StatusWarn")
            self.ffmpeg_badge.setText("Brak FFmpeg")
            self.ffmpeg_badge.setToolTip(
                "Nie znaleziono ffmpeg w PATH.\n"
                "macOS: brew install ffmpeg\n"
                "Windows: winget install Gyan.FFmpeg\n"
                "Lub wskaż plik ręcznie przyciskiem obok."
            )
        self.ffmpeg_badge.style().unpolish(self.ffmpeg_badge)
        self.ffmpeg_badge.style().polish(self.ffmpeg_badge)

    def _choose_custom_ffmpeg(self) -> None:
        file_filter = "FFmpeg (ffmpeg.exe);;Wszystkie pliki (*.*)" if sys.platform == "win32" else "Wszystkie pliki (*)"
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Wskaż plik wykonywalny ffmpeg",
            "",
            file_filter,
        )
        if selected:
            self._custom_ffmpeg_path = selected
            self._refresh_ffmpeg_status()

    def _choose_input_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz plik wideo lub audio",
            str(self._selected_file.parent) if self._selected_file else "",
            FILE_DIALOG_FILTER,
        )
        if selected:
            self._set_input_file(Path(selected))

    def _set_input_file(self, path: Path) -> None:
        self._selected_file = path
        self.drop_zone.set_selected_file(path)
        if self._custom_output_dir is None:
            self.output_dir_edit.setText(str(path.parent))
        self.output_name_edit.setPlaceholderText(
            f"Domyślnie: {path.stem} (bez rozszerzenia)"
        )
        self.status_label.setText(f"Gotowy do przetworzenia: {path.name}")
        self._update_controls_state()

    def _choose_output_dir(self) -> None:
        start_dir = (
            str(self._custom_output_dir)
            if self._custom_output_dir
            else (str(self._selected_file.parent) if self._selected_file else "")
        )
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Wybierz folder zapisu wyników",
            start_dir,
        )
        if chosen:
            self._custom_output_dir = Path(chosen)
            self.output_dir_edit.setText(chosen)

    def _reset_output_dir(self) -> None:
        self._custom_output_dir = None
        if self._selected_file:
            self.output_dir_edit.setText(str(self._selected_file.parent))
        else:
            self.output_dir_edit.clear()

    def _update_controls_state(self) -> None:
        running = self._worker is not None and self._worker.isRunning()
        mp3_enabled = self.convert_cb.isChecked()
        whisper_enabled = self.transcribe_cb.isChecked()

        self.bitrate_combo.setEnabled(mp3_enabled and not running)
        self.model_combo.setEnabled(whisper_enabled and not running)
        self.lang_combo.setEnabled(whisper_enabled and not running)
        self.format_combo.setEnabled(whisper_enabled and not running)

        self.convert_cb.setEnabled(not running)
        self.transcribe_cb.setEnabled(not running)
        self.choose_file_btn.setEnabled(not running)
        self.choose_out_btn.setEnabled(not running)
        self.reset_out_btn.setEnabled(not running)
        self.output_name_edit.setEnabled(not running)
        self.reset_name_btn.setEnabled(not running)
        self.ffmpeg_pick_btn.setEnabled(not running)
        self.drop_zone.setAcceptDrops(not running)

        can_start = (
            not running
            and self._selected_file is not None
            and (mp3_enabled or whisper_enabled)
        )
        self.start_btn.setEnabled(can_start)
        self.cancel_btn.setEnabled(running)

        if not running and not (mp3_enabled or whisper_enabled):
            self.status_label.setText("Zaznacz przynajmniej jedno zadanie (MP3 lub Transkrypcja).")

    def _start_processing(self) -> None:
        if self._selected_file is None:
            return

        do_mp3 = self.convert_cb.isChecked()
        do_whisper = self.transcribe_cb.isChecked()
        if not (do_mp3 or do_whisper):
            return

        if do_mp3 and not find_ffmpeg(self._custom_ffmpeg_path):
            QMessageBox.warning(
                self,
                "Brak FFmpeg",
                "Aby przekonwertować wideo na MP3, wymagany jest program FFmpeg.\n\n"
                "Na macOS zainstaluj go poleceniem: brew install ffmpeg\n"
                "Na Windowsie: winget install Gyan.FFmpeg\n\n"
                "Możesz też wskazać plik wykonywalny ręcznie przyciskiem „Wskaż ffmpeg…”.",
            )
            return

        raw_name = self.output_name_edit.text().strip()
        output_stem: Optional[str] = None
        if raw_name:
            output_stem = _sanitize_output_stem(raw_name)
            if not output_stem:
                QMessageBox.warning(
                    self,
                    "Nieprawidłowa nazwa pliku",
                    "Podana nazwa pliku wyjściowego nie zawiera poprawnych znaków.\n"
                    "Wpisz inną nazwę lub zostaw pole puste, aby użyć nazwy pliku źródłowego.",
                )
                return

        output_dir = self._custom_output_dir or self._selected_file.parent
        self._last_output_dir = output_dir
        self._last_plain_text = ""

        self.preview_edit.clear()
        self.progress_bar.setValue(0)
        self.copy_btn.setEnabled(False)
        self.open_folder_btn.setEnabled(False)

        options = TaskOptions(
            input_path=self._selected_file,
            output_dir=output_dir,
            do_convert_mp3=do_mp3,
            mp3_bitrate=str(self.bitrate_combo.currentData()),
            do_transcribe=do_whisper,
            whisper_model=str(self.model_combo.currentData()),
            language=self.lang_combo.currentData(),
            output_formats=tuple(self.format_combo.currentData()),
            output_stem=output_stem,
            ffmpeg_custom_path=self._custom_ffmpeg_path,
        )

        self._worker = ProcessingWorker(options=options, transcriber=self._transcriber, parent=self)
        self._worker.status_changed.connect(self.status_label.setText)
        self._worker.progress_changed.connect(self.progress_bar.setValue)
        self._worker.segment_ready.connect(self.preview_edit.appendPlainText)
        self._worker.finished_ok.connect(self._on_finished_ok)
        self._worker.failed.connect(self._on_failed)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker.finished.connect(self._on_worker_cleanup)

        self._update_controls_state()
        self._worker.start()

    def _cancel_processing(self) -> None:
        if self._worker and self._worker.isRunning():
            self.cancel_btn.setEnabled(False)
            self._worker.request_cancel()

    def _on_finished_ok(self, saved_files: list, plain_text: str) -> None:
        self._last_plain_text = plain_text
        self.copy_btn.setEnabled(bool(plain_text.strip()))
        self.open_folder_btn.setEnabled(self._last_output_dir is not None)

        if saved_files:
            summary_lines = ["", "--- Zapisane pliki ---"] + [f"• {p}" for p in saved_files]
            self.preview_edit.appendPlainText("\n".join(summary_lines))

    def _on_failed(self, error_msg: str) -> None:
        QMessageBox.critical(self, "Błąd przetwarzania", error_msg)

    def _on_cancelled(self) -> None:
        self.progress_bar.setValue(0)
        self.preview_edit.appendPlainText("\n[Anulowano przez użytkownika]")

    def _on_worker_cleanup(self) -> None:
        self._worker = None
        self._update_controls_state()

    def _copy_transcript(self) -> None:
        if self._last_plain_text.strip():
            QApplication.clipboard().setText(self._last_plain_text)
            self.status_label.setText("Skopiowano transkrypcję do schowka.")

    def _open_last_output_folder(self) -> None:
        if self._last_output_dir and self._last_output_dir.exists():
            _open_folder_in_file_manager(self._last_output_dir)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._worker and self._worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Zadanie w toku",
                "Przetwarzanie nadal trwa. Czy chcesz je przerwać i zamknąć aplikację?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self._worker.request_cancel()
            self._worker.wait(5000)
        event.accept()
