# Nauka Pythona – Etap 1: Struktura projektu i warstwa `app/core/`

Ten materiał omawia kluczowe mechanizmy Pythona zastosowane w pierwszym etapie projektu **Video Transcriber** (`pyproject.toml`, `ffmpeg_converter.py`, `transcriber.py`, `downloader.py`). Możesz wrzucić ten plik bezpośrednio jako źródło do **NotebookLM**.

---

## 1. Struktura pakietów i plik `__init__.py`

W projekcie rozdzieliliśmy logikę od interfejsu graficznego:
- `app/core/` – czysta logika (FFmpeg, Whisper, przyszły downloader), bez zależności od `PySide6`.
- `app/ui/` – warstwa okienkowa.

Pliki `__init__.py` w katalogach oznaczają je jako **pakiety Pythona**, dzięki czemu możemy używać czytelnych importów bezwzględnych:
```python
from app.core.ffmpeg_converter import CancelledError
```

### `pyproject.toml` vs `requirements.txt`
- `requirements.txt` – prosta lista pakietów dla `pip install -r requirements.txt`.
- `pyproject.toml` – nowoczesny standard konfiguracji projektów Pythona (PEP 621). Narzędzia takie jak IntelliJ IDEA, PyCharm, `pip` czy `pytest` automatycznie czytają z niego wymagania wersji Pythona (`requires-python = ">=3.10"`) i zależności.

---

## 2. Nowoczesna praca ze ścieżkami: `pathlib.Path`

Zamiast łączyć ścieżki tekstowo (`"folder/" + nazwa`), w nowoczesnym Pythonie używamy obiektów `Path` z modułu `pathlib`:
```python
from pathlib import Path

output_path = output_dir / f"{base_stem}.txt"
output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(plain_text, encoding="utf-8")
```
**Dlaczego to ważne (zwłaszcza między Windows a macOS)?**
- Operator `/` działa poprawnie na obu systemach (`\` na Windowsie, `/` na macOS).
- Metody `.is_file()`, `.exists()`, `.parent`, `.name`, `.stem` (nazwa bez rozszerzenia) są czytelniejsze i mniej podatne na błędy niż starszy moduł `os.path`.

---

## 3. Uruchamianie zewnętrznych programów: `subprocess`

W `app/core/ffmpeg_converter.py` uruchamiamy program `ffmpeg` z poziomu Pythona na dwa sposoby:

1. **`subprocess.run(...)`** – uruchamia komendę i czeka na jej zakończenie (użyte w `probe_duration_seconds`, żeby szybko odczytać długość filmu).
2. **`subprocess.Popen(...)`** – uruchamia proces w tle i pozwala **czytać jego wyjście linia po linii na żywo** (`for raw_line in proc.stdout:`). Dzięki temu:
   - obliczamy postęp w procentach (`out_time_us=...`) w trakcie konwersji,
   - możemy natychmiast przerwać proces (`proc.terminate()`), gdy użytkownik kliknie „Anuluj”.

---

## 4. Typowanie, `@dataclass` i `Protocol`

### `from __future__ import annotations`
Na początku plików włącza opóźnioną ewaluację adnotacji typów, co ułatwia pisanie nowoczesnych podpowiedzi typów (np. `list[Path]`, `Optional[str]`).

### `@dataclass(frozen=True)`
W `app/core/transcriber.py` użyliśmy klas danych dla wyników transkrypcji:
```python
@dataclass(frozen=True)
class TranscriptSegment:
    index: int
    start: float
    end: float
    text: str
```
- Python automatycznie generuje `__init__`, `__repr__` i `__eq__`.
- `frozen=True` sprawia, że obiekt jest **niemutowalny (immutable)** – po utworzeniu nie można przypadkowo zmienić jego pól.

### `Protocol` (programowanie pod interfejs)
W `app/core/downloader.py` zdefiniowaliśmy `class VideoDownloader(Protocol)` – to odpowiednik interfejsu z Javy/TypeScriptu oparty na *duck typing*. Dowolna klasa w Etapie 2, która zaimplementuje metodę `download(...)` o pasującej sygnaturze, automatycznie spełni ten kontrakt bez konieczności dziedziczenia.

---

## 5. Callbacki (`Callable`) – oddzielenie logiki od GUI

Zauważ, że `convert_to_mp3(...)` i `WhisperTranscriber.transcribe(...)` **nic nie wiedzą o PySide6**. Zamiast tego przyjmują funkcje zwrotne (*callbacks*):
- `on_progress: Optional[Callable[[int], None]]` – funkcja przyjmująca `int` (0–100) i nic niezwracająca (`None`),
- `on_segment: Optional[Callable[[str], None]]` – funkcja wywoływana dla każdego nowego zdania z Whispera,
- `is_cancelled: Optional[Callable[[], bool]]` – funkcja bez argumentów zwracająca `True`, jeśli użytkownik anulował zadanie.

Dzięki temu ten sam kod `app/core/` zadziała w GUI (PySide6), w aplikacji konsolowej (CLI), jak i w testach jednostkowych.

---

## 6. Pytania kontrolne do powtórki (np. do quizu w NotebookLM)

1. Czym różni się `subprocess.run()` od `subprocess.Popen()` i dlaczego do konwersji z paskiem postępu wybraliśmy `Popen`?
2. Co daje argument `frozen=True` w dekoratorze `@dataclass`?
3. Dlaczego warstwa `app/core/` używa callbacków (`on_progress`, `is_cancelled`) zamiast bezpośrednio aktualizować `QProgressBar` z PySide6?
4. Jak `divmod()` w `format_srt_timestamp()` zapobiega błędom zaokrągleń czasu typu `00:00:60,000`?
