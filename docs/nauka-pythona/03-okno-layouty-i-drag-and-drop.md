# Nauka Pythona – Etap 3: Okno `QMainWindow`, layouty i zdarzenia (*Drag & Drop*)

Ten materiał omawia budowę głównego okna aplikacji w `app/ui/main_window.py` oraz punkt startowy w `main.py`. Możesz wrzucić ten plik jako kolejne źródło do **NotebookLM**.

---

## 1. Punkt startowy aplikacji (`if __name__ == "__main__":`)

W `main.py` zastosowaliśmy klasyczny wzorzec Pythona:
```python
if __name__ == "__main__":
    raise SystemExit(main())
```
**Dlaczego to ważne?**
- Gdy uruchamiasz plik bezpośrednio (`python main.py`), zmienna `__name__` ma wartość `"__main__"` i aplikacja startuje.
- Gdy inny plik (np. test) zaimportuje coś z `main.py`, `__name__` będzie równe `"main"` i okno nie otworzy się przypadkowo podczas importu.
- `app.exec()` uruchamia nieskończoną pętlę zdarzeń Qt i zwraca kod wyjścia (`0` przy poprawnym zamknięciu), który `SystemExit(...)` przekazuje systemowi operacyjnemu.

---

## 2. Dziedziczenie po klasach Qt i `super().__init__()`

W `app/ui/main_window.py` zdefiniowaliśmy dwie własne klasy widgetów:
- `class DropZoneFrame(QFrame)` – własna strefa przeciągania plików,
- `class MainWindow(QMainWindow)` – główne okno aplikacji.

W obu konstruktorach (`__init__`) jako pierwszą instrukcję wywołujemy `super().__init__(...)`, aby klasa bazowa Qt poprawnie zainicjalizowała obiekt po stronie C++.

---

## 3. Layouty zamiast sztywnych współrzędnych

W profesjonalnym GUI (zwłaszcza między macOS a Windows, gdzie czcionki i paski tytułu mają różne rozmiary) **nie ustawiamy pozycji przycisków w pikselach**. Zamiast tego zagnieżdżamy layouty:
- `QVBoxLayout` – układa elementy jeden pod drugim (pionowo),
- `QHBoxLayout` – układa elementy obok siebie (poziomo),
- `QGridLayout` – układa etykiety i listy rozwijane (`QComboBox`) w równej siatce wierszy i kolumn.

Dodatkowo `addStretch()` wpycha pustą elastyczną przestrzeń (np. rozsuwa przyciski *Rozpocznij/Anuluj* na lewo, a *Kopiuj/Otwórz folder* na prawo).

---

## 4. Przechowywanie danych w `QComboBox` (`addItem(etykieta, dane)`)

Świetny trik z Qt zastosowany przy wyborze bitrate, modelu Whisper, języka i formatu zapisu:
```python
self.format_combo.addItem("Oba formaty (.txt + .srt)", ("txt", "srt"))
# Później przy odczycie:
output_formats = tuple(self.format_combo.currentData())
```
Użytkownik widzi czytelny opis po polsku, a program odczytuje bezpośrednio gotową krotkę `("txt", "srt")` zamiast parsować tekst z listy rozwijanej!

---

## 5. Obsługa zdarzeń (*Events*): Drag & Drop i zamykanie okna

Qt pozwala nadpisywać wbudowane metody zdarzeń:
- `dragEnterEvent(event)` – sprawdza, czy przeciągany element to lokalny plik o obsługiwanym rozszerzeniu (`SUPPORTED_MEDIA_EXTENSIONS`). Jeśli tak, akceptuje zdarzenie i ustawia właściwość `dragActive = True` (ramka podświetla się na niebiesko).
- `dropEvent(event)` – odczytuje ścieżkę upuszczonego pliku i emituje własny sygnał `self.file_dropped.emit(candidate)`.
- `closeEvent(event)` – przechwytuje kliknięcie `X` na oknie: jeśli wątek roboczy nadal działa, pyta użytkownika o potwierdzenie i wywołuje `event.ignore()`, gdy użytkownik kliknie „Nie”.

---

## 6. Kod wieloplatformowy (`sys.platform`)

Otwieranie folderu wynikowego działa inaczej na macOS i Windowsie, więc rozróżniamy system przez `sys.platform`:
- macOS (`"darwin"`): `subprocess.Popen(["open", str(folder)])`
- Windows (`"win32"`): `os.startfile(str(folder))`
- Linux: `subprocess.Popen(["xdg-open", str(folder)])`

---

## 7. Pytania kontrolne do powtórki (NotebookLM)

1. Po co stosuje się warunek `if __name__ == "__main__":` w pliku `main.py`?
2. Dlaczego w `QComboBox` warto przekazywać drugi argument w `addItem(label, data)` i odczytywać go przez `currentData()`?
3. Jak działa mechanizm `dragEnterEvent` / `dropEvent` w klasie `DropZoneFrame`?
4. Co robi `event.ignore()` wewnątrz `closeEvent()`, gdy użytkownik kliknie „Nie” podczas trwającej transkrypcji?
