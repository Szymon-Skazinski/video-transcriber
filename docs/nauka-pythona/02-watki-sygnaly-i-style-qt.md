# Nauka Pythona – Etap 2: Wątki `QThread`, sygnały Qt i style QSS

Ten materiał omawia mechanizmy zastosowane w `app/ui/worker.py` oraz `app/ui/styles.py`. Możesz dodać ten plik jako kolejne źródło do **NotebookLM**.

---

## 1. Dlaczego GUI potrzebuje osobnego wątku (`QThread`)?

Każda aplikacja okienkowa działa w pętli zdarzeń (**Event Loop**), która w głównym wątku (UI thread):
- rysuje okno i kontrolki,
- reaguje na kliknięcia myszą i klawiaturę,
- odświeża pasek postępu.

Gdybyśmy wywołali `convert_to_mp3()` lub `transcribe()` bezpośrednio po kliknięciu przycisku „Start”, główny wątek zostałby zablokowany na kilka minut – system uznałby aplikację za zawieszoną (*„Brak odpowiedzi”*), a przycisk „Anuluj” nie zadziałałby wcale.

Dlatego ciężką pracę przenosimy do klasy dziedziczącej po `QThread`:
```python
class ProcessingWorker(QThread):
    def run(self) -> None:
        # Kod wykonywany w osobnym wątku w tle
        ...
```
Wątek uruchamia się metodą `worker.start()` (nigdy bezpośrednio `worker.run()`, bo `run()` wykonałoby się w głównym wątku!).

---

## 2. Bezpieczna komunikacja z GUI: Sygnały (`Signal`)

W Qt (PySide6) **nie wolno modyfikować kontrolek GUI bezpośrednio z wątku roboczego** (grozi to awarią programu). Zamiast tego wątek roboczy deklaruje **sygnały** na poziomie klasy i emituje je (`.emit(...)`), a główne okno podpina do nich swoje metody (*sloty*):

```python
class ProcessingWorker(QThread):
    progress_changed = Signal(int)
    segment_ready = Signal(str)

    # Wewnątrz run():
    self.progress_changed.emit(45)
```

Qt automatycznie kolejkuje taki sygnał i bezpiecznie wywołuje podpiętą metodę w głównym wątku GUI. To klasyczny wzorzec projektowy **Observer**.

---

## 3. Bezpieczne anulowanie między wątkami: `threading.Event`

Przycisk „Anuluj” działa w wątku GUI, a pętla FFmpeg/Whisper działa w wątku roboczym. Do przekazania flagi „zatrzymaj się” między wątkami używamy `threading.Event()`:
- `self._cancel_event.set()` – ustawia flagę (wywoływane z GUI),
- `self._cancel_event.is_set()` – sprawdza flagę (wywoływane w pętli FFmpeg/Whisper).

`threading.Event` jest bezpieczny wielowątkowo (*thread-safe*), w przeciwieństwie do gołych zmiennych współdzielonych przy bardziej złożonych operacjach.

---

## 4. Funkcje zagnieżdżone i domknięcia (*Closures*)

W `ProcessingWorker.run()` skalujemy postęp dwóch etapów na jeden wspólny pasek `0..100%` (FFmpeg dostaje `0..30%`, a wolniejszy Whisper `30..100%`):
```python
def on_whisper_progress(pct: int) -> None:
    overall = whisper_start + int(pct * whisper_span / 100)
    self.progress_changed.emit(min(100, overall))
```
Funkcja `on_whisper_progress` jest **domknięciem (*closure*)** – zapamiętuje wartości zmiennych `whisper_start` i `whisper_span` ze swojego otoczenia i dostosowuje sygnaturę callbacku `(pct: int) -> None`, której oczekuje `WhisperTranscriber.transcribe(...)`.

---

## 5. Stylizacja QSS (Qt Style Sheets)

Plik `app/ui/styles.py` zawiera arkusz **QSS** – odpowiednik CSS dla aplikacji desktopowych Qt:
- Selektor `#Card` (`QFrame#Card`) trafia w widget, któremu w Pythonie nadano nazwę obiektu: `frame.setObjectName("Card")`.
- Selektor atrybutu `QFrame#DropZone[dragActive="true"]` pozwala dynamicznie zmienić kolor ramki w trakcie przeciągania pliku nad oknem bez ręcznego przepisywania stylów w kodzie.

---

## 6. Pytania kontrolne do powtórki (NotebookLM)

1. Jaka jest różnica między wywołaniem `worker.start()` a `worker.run()` na obiekcie `QThread`?
2. Dlaczego wątek roboczy używa `Signal.emit(...)` zamiast bezpośrednio wywoływać `progress_bar.setValue(50)`?
3. Do czego służy `threading.Event` w klasie `ProcessingWorker`?
4. Jak działa domknięcie (*closure*) w funkcji `on_whisper_progress`?
