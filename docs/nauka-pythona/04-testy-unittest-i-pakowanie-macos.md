# Nauka Pythona – Etap 4: Testy jednostkowe (`unittest`, `mock`) i pakowanie `.app`

Ten materiał omawia testowanie logiki z `tests/test_core.py` oraz budowanie samodzielnej aplikacji macOS w `build_macos.sh`. Możesz dodać ten plik jako czwarte źródło do **NotebookLM**.

---

## 1. Testy jednostkowe z wbudowanym modułem `unittest`

Python ma wbudowaną bibliotekę `unittest` (nie wymaga instalowania dodatkowych paczek). Testy piszemy jako klasy dziedziczące po `unittest.TestCase`, a metody testowe **muszą zaczynać się od `test_`**:

```python
class TestTimestampFormatting(unittest.TestCase):
    def test_srt_timestamp_no_rounding_overflow(self) -> None:
        self.assertEqual(format_srt_timestamp(59.9999), "00:01:00,000")
```

Najczęściej używane asercje:
- `self.assertEqual(a, b)` – sprawdza równość wartości,
- `with self.assertRaises(FFmpegError):` – sprawdza, czy dany kod **rzuca oczekiwany wyjątek** (np. przy braku pliku wejściowego).

Uruchamianie wszystkich testów w katalogu `tests/`:
```bash
python -m unittest discover -s tests -v
```

---

## 2. Izolacja testów: `unittest.mock.patch` i `tempfile.TemporaryDirectory`

### `patch(...)` – podmienianie zależności w trakcie testu
Chcemy przetestować, jak zachowa się `convert_to_mp3()`, gdy w systemie brakuje programu `ffmpeg` – **niezależnie od tego**, czy na naszym komputerze `ffmpeg` jest zainstalowany czy nie:
```python
with patch("app.core.ffmpeg_converter.find_ffmpeg", return_value=None):
    with self.assertRaises(FFmpegError):
        convert_to_mp3(Path("nonexistent.mp4"), Path("out.mp3"))
```
Blok `with patch(...)` tymczasowo podmienia wynik funkcji `find_ffmpeg` na `None`, a po wyjściu z bloku automatycznie przywraca oryginał.

### `tempfile.TemporaryDirectory()` – czyste pliki testowe
Zamiast zaśmiecać dysk plikami testowymi, tworzymy katalog tymczasowy za pomocą menedżera kontekstu `with`:
```python
with tempfile.TemporaryDirectory() as tmp:
    dummy_audio = Path(tmp) / "sample.mp3"
    dummy_audio.write_bytes(b"fake-mp3")
    ...
# Tutaj cały katalog tmp i jego zawartość są już automatycznie usunięte!
```

---

## 3. Jak PyInstaller buduje aplikację `.app` na macOS?

W `build_macos.sh` używamy `PyInstaller`:
- `--windowed` – na macOS tworzy natywny pakiet `VideoTranscriber.app` (uruchamiany dwuklikiem bez otwierania czarnego okna terminala).
- `--onedir` – szybszy start aplikacji na macOS niż `--onefile` (nie rozpakowuje za każdym razem całego Qt i `ctranslate2` do `/tmp`).
- `--add-binary "${FFMPEG_BIN}:."` – kopiuje binarkę `ffmpeg` bezpośrednio do środka paczki `.app`.
- W kodzie (`app/core/ffmpeg_converter.py`) sprawdzamy `getattr(sys, "_MEIPASS", None)` oraz `getattr(sys, "frozen", False)`, żeby aplikacja potrafiła odnaleźć dołączone `ffmpeg` zarówno w trybie zwykłego `python main.py`, jak i po spakowaniu do `.app`.

---

## 4. Pytania kontrolne do powtórki (NotebookLM)

1. Dlaczego w testach jednostkowych używamy `unittest.mock.patch` zamiast polegać na realnie zainstalowanym `ffmpeg` w systemie?
2. Jak działa blok `with tempfile.TemporaryDirectory() as tmp:` i co dzieje się po jego zakończeniu?
3. Do czego służy `with self.assertRaises(CancelledError):`?
4. Dlaczego dla aplikacji GUI na macOS (`PySide6` + `faster-whisper`) tryb `--onedir` w PyInstaller jest lepszy niż `--onefile`?
