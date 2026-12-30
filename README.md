# Video Transcriber (FFmpeg + Whisper GUI)

Wieloplatformowa aplikacja okienkowa w Pythonie (**PySide6 / Qt 6**) przeznaczona na **macOS** (oraz Windows do wygodnego developmentu), która pełni rolę nakładki GUI na:
- **FFmpeg** – konwersja plików wideo do `.mp3` z wyborem jakości (bitrate) i paskiem postępu,
- **faster-whisper** – lokalna, darmowa transkrypcja offline do `.txt`, `.srt` lub obu formatów naraz z podglądem tekstu na żywo.

Architektura projektu zawiera przygotowaną zakładkę oraz interfejs `app/core/downloader.py` pod **Etap 2** (pobieranie wideo bezpośrednio z linku ze strony wymagającej logowania).

---

## Struktura projektu

```text
video-transcriber/
├── main.py                      # Punkt startowy aplikacji GUI
├── pyproject.toml               # Konfiguracja projektu (PEP 621 / IntelliJ IDEA)
├── requirements.txt             # Lista zależności Python
├── build_macos.sh               # Skrypt budujący paczkę VideoTranscriber.app na macOS
├── app/
│   ├── core/
│   │   ├── ffmpeg_converter.py  # Wykrywanie FFmpeg (w tym macOS Homebrew/.app) i konwersja MP3
│   │   ├── transcriber.py       # Lokalny faster-whisper + eksport .txt / .srt
│   │   └── downloader.py        # Protokół pod Etap 2 (pobieranie z URL po zalogowaniu)
│   └── ui/
│       ├── main_window.py       # Główne okno PySide6 (Drag & Drop, checkboxy, podgląd)
│       ├── worker.py            # Wątek roboczy QThread z bezpiecznym anulowaniem
│       └── styles.py            # Arkusz stylów QSS inspirowany macOS
├── tests/
│   └── test_core.py             # Testy jednostkowe logiki core
└── docs/nauka-pythona/          # Notatki Markdown z kolejnych etapów (gotowe pod NotebookLM)
```

---

## Uruchomienie w IntelliJ IDEA (Windows / macOS)

1. Zainstaluj oficjalną wtyczkę **Python** (IntelliJ Ultimate) lub **Python Community Edition** (IntelliJ Community) w `Settings -> Plugins`.
2. Otwórz ten katalog (`File -> Open -> video-transcriber`).
3. Skonfiguruj interpreter Pythona (`Settings -> Project -> Python Interpreter -> Add Interpreter -> Virtualenv Environment`, Python 3.10+).
4. Zainstaluj zależności w terminalu IDE:
   ```bash
   pip install -r requirements.txt
   ```
5. Zainstaluj **FFmpeg**:
   - **macOS (Homebrew):** `brew install ffmpeg`
   - **Windows (WinGet):** `winget install Gyan.FFmpeg`
6. Uruchom `main.py` (prawy przycisk na `main.py -> Run 'main'`).

*Uwaga (Windows + Git przez WSL):* w `Settings -> Version Control -> Git` możesz wskazać ścieżkę `\\wsl.localhost\Debian\usr\bin\git`, a katalog projektu podpiąć w `Settings -> Version Control -> Directory Mappings`.

---

## Budowanie aplikacji `.app` na macOS

Na komputerze Mac (w aktywnym `.venv` z zainstalowanymi zależnościami):

```bash
chmod +x build_macos.sh
./build_macos.sh
```

Gotowa aplikacja powstanie w `dist/VideoTranscriber.app` (oraz archiwum `dist/VideoTranscriber-macos-arm64.zip` z wyliczoną sumą `SHA256`).

---

## Dystrybucja i instalacja przez Homebrew (macOS)

Projekt zawiera gotową definicję **Homebrew Cask** (`Casks/video-transcriber.rb`) oraz automatyczny workflow **GitHub Actions** (`.github/workflows/release-macos.yml`), który buduje `.app` na wirtualnym Macu (`macos-latest`).

1. Wypchnij repozytorium na GitHuba i podmień `<TWOJ-NICK-GITHUB>` w pliku `Casks/video-transcriber.rb`.
2. Utwórz i wypchnij tag wersji:
   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```
3. GitHub Actions automatycznie uruchomi testy, zbuduje `VideoTranscriber-macos-arm64.zip`, wyliczy `SHA256` i opublikuje **GitHub Release**.
4. (Opcjonalnie) Wklej wygenerowany `SHA256` do `Casks/video-transcriber.rb` zamiast `:no_check`.
5. Na Macu zainstaluj aplikację (wraz z automatyczną instalacją `ffmpeg`):
   ```bash
   brew tap Szymon-Skazinski/video-transcriber https://github.com/Szymon-Skazinski/video-transcriber
   brew trust Szymon-Skazinski/video-transcriber   # wymagane w Homebrew 6.0+ (Tap Trust)
   brew install --cask Szymon-Skazinski/video-transcriber/video-transcriber
   ```

---

## Uruchamianie testów

```bash
python -m unittest discover -s tests -v
```
