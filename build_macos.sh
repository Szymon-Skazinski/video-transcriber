#!/usr/bin/env bash
set -euo pipefail

# Build a standalone macOS .app bundle (dist/VideoTranscriber.app)
# and a Homebrew-ready zip archive (dist/VideoTranscriber-macos-arm64.zip).
# Run on macOS inside your activated .venv:
#   chmod +x build_macos.sh
#   ./build_macos.sh

APP_NAME="VideoTranscriber"
ZIP_PATH="dist/${APP_NAME}-macos-arm64.zip"

if ! command -v pyinstaller >/dev/null 2>&1; then
  echo "Błąd: pyinstaller nie jest zainstalowany w aktywnym środowisku."
  echo "Uruchom: pip install -r requirements.txt"
  exit 1
fi

EXTRA_ARGS=()

# Auto-bundle Homebrew ffmpeg if available so Finder-launched .app works out of the box
FFMPEG_BIN=""
if command -v ffmpeg >/dev/null 2>&1; then
  FFMPEG_BIN="$(command -v ffmpeg)"
elif [ -x "/opt/homebrew/bin/ffmpeg" ]; then
  FFMPEG_BIN="/opt/homebrew/bin/ffmpeg"
elif [ -x "/usr/local/bin/ffmpeg" ]; then
  FFMPEG_BIN="/usr/local/bin/ffmpeg"
fi

if [ -n "$FFMPEG_BIN" ]; then
  echo "Dołączanie lokalnej binarki FFmpeg: $FFMPEG_BIN"
  EXTRA_ARGS+=(--add-binary "${FFMPEG_BIN}:.")
else
  echo "Uwaga: nie znaleziono ffmpeg – paczka .app będzie wymagać 'brew install ffmpeg' na Macu."
fi

pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --onedir \
  --name "$APP_NAME" \
  --collect-all faster_whisper \
  --collect-all ctranslate2 \
  "${EXTRA_ARGS[@]}" \
  main.py

ditto -c -k --sequesterRsrc --keepParent "dist/${APP_NAME}.app" "$ZIP_PATH"
SHA256="$(shasum -a 256 "$ZIP_PATH" | awk '{print $1}')"

echo ""
echo "Gotowe! Aplikacja: dist/${APP_NAME}.app"
echo "Archiwum Homebrew: ${ZIP_PATH}"
echo "SHA256:            ${SHA256}"
