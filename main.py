from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app.logging_setup import setup_logging
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLESHEET


def main() -> int:
    log_handler = setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("Video Transcriber")
    app.setOrganizationName("VideoTranscriber")
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow(log_handler)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
