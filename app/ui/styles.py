"""Modern macOS-inspired QSS stylesheet for PySide6 (works cleanly on macOS & Windows)."""

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F5F6F8;
    color: #1D1D1F;
    font-family: ".AppleSystemUIFont", "SF Pro Text", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
}

QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E5EA;
    border-radius: 12px;
}

QLabel#AppTitle {
    font-size: 20px;
    font-weight: 700;
    color: #111827;
    background: transparent;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #6B7280;
    background: transparent;
}

QLabel#SectionTitle {
    font-size: 13px;
    font-weight: 600;
    color: #111827;
    background: transparent;
}

QLabel#MutedLabel {
    color: #6B7280;
    font-size: 12px;
    background: transparent;
}

QLabel#StatusOk {
    color: #065F46;
    background-color: #D1FAE5;
    border: 1px solid #A7F3D0;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 500;
}

QLabel#StatusWarn {
    color: #92400E;
    background-color: #FEF3C7;
    border: 1px solid #FDE68A;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 500;
}

QFrame#DropZone {
    background-color: #F9FAFB;
    border: 2px dashed #CBD5E1;
    border-radius: 10px;
}

QFrame#DropZone[dragActive="true"] {
    background-color: #EFF6FF;
    border: 2px dashed #2563EB;
}

QTabWidget::pane {
    border: 1px solid #E2E5EA;
    border-radius: 10px;
    background-color: #FFFFFF;
    top: -1px;
}

QTabBar::tab {
    background-color: #E9ECF1;
    color: #4B5563;
    border: 1px solid #E2E5EA;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 7px 16px;
    margin-right: 4px;
    font-weight: 500;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #111827;
    font-weight: 600;
}

QTabBar::tab:hover:!selected {
    background-color: #DFE4EC;
}

QCheckBox {
    spacing: 8px;
    font-weight: 600;
    color: #111827;
    background: transparent;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid #9CA3AF;
    background-color: #FFFFFF;
}

QCheckBox::indicator:checked {
    background-color: #2563EB;
    border: 1px solid #2563EB;
}

QComboBox, QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 20px;
    color: #111827;
}

QComboBox:hover, QLineEdit:hover {
    border-color: #9CA3AF;
}

QComboBox:focus, QLineEdit:focus {
    border-color: #2563EB;
}

QComboBox:disabled, QLineEdit:disabled {
    background-color: #F3F4F6;
    color: #9CA3AF;
}

QPushButton {
    background-color: #FFFFFF;
    color: #1F2937;
    border: 1px solid #D1D5DB;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F3F4F6;
    border-color: #9CA3AF;
}

QPushButton:pressed {
    background-color: #E5E7EB;
}

QPushButton:disabled {
    background-color: #F3F4F6;
    color: #9CA3AF;
    border-color: #E5E7EB;
}

QPushButton#PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    font-weight: 600;
    padding: 9px 22px;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#PrimaryButton:pressed {
    background-color: #1E40AF;
}

QPushButton#PrimaryButton:disabled {
    background-color: #93C5FD;
    border-color: #93C5FD;
    color: #EFF6FF;
}

QPushButton#CancelButton {
    background-color: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
    font-weight: 600;
    padding: 9px 18px;
}

QPushButton#CancelButton:hover {
    background-color: #FEE2E2;
}

QProgressBar {
    background-color: #E5E7EB;
    border: none;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    font-size: 11px;
    color: #374151;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 6px;
}

QPlainTextEdit#TranscriptPreview {
    background-color: #F9FAFB;
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    padding: 8px;
    font-family: "SF Mono", "Menlo", "Consolas", "Courier New", monospace;
    font-size: 12px;
    color: #1F2937;
}
"""
