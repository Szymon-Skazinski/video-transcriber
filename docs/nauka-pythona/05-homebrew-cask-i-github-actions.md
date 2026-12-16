# Nauka Pythona – Etap 5: Dystrybucja na macOS (Homebrew Cask + GitHub Actions)

Ten materiał wyjaśnia, jak aplikacja Pythona trafia do menedżera pakietów **Homebrew** na macOS bez ręcznego budowania na Macu (z użyciem `.github/workflows/release-macos.yml` i `Casks/video-transcriber.rb`).

---

## 1. Homebrew Formula vs Homebrew Cask

W Homebrew istnieją dwa rodzaje paczek:
- **Formula** (`Formula/*.rb`) – głównie narzędzia konsolowe (CLI) i biblioteki (np. `ffmpeg`, `git`, `python`).
- **Cask** (`Casks/*.rb`) – aplikacje okienkowe GUI dystrybuowane jako gotowe paczki `.app` / `.dmg` / `.zip` (np. `visual-studio-code`, `intellij-idea`, nasz `video-transcriber`).

Nasz plik `Casks/video-transcriber.rb` definiuje:
- `url` i `version` – skąd Homebrew pobiera archiwum `.zip` z GitHub Releases,
- `depends_on formula: "ffmpeg"` – Homebrew automatycznie zainstaluje `ffmpeg` przed uruchomieniem naszej aplikacji,
- `app "VideoTranscriber.app"` – przenosi paczkę do `/Applications`,
- `postflight` z `xattr -cr` – zdejmuje flagę kwarantanny macOS Gatekeepera dla aplikacji bez płatnego podpisu Apple Developer.

---

## 2. Dlaczego w GitHub Actions używamy `macos-latest` i `ditto`?

- **Brak cross-kompilacji w PyInstallerze**: binarkę `.app` dla macOS trzeba zbudować na macOS. GitHub Actions udostępnia darmowe wirtualne maszyny `macos-latest` (Apple Silicon `arm64`), więc nawet pracując na Windowsie możesz automatycznie wydawać nowe wersje na Maca samym poleceniem `git tag v0.1.0 && git push origin v0.1.0`.
- **`ditto` zamiast zwykłego `zip`**: na macOS paczka `.app` zawiera dowiązania symboliczne (*symlinks*) i metadane pakietu. Polecenie `ditto -c -k --sequesterRsrc --keepParent` zachowuje je w 100% poprawnie, podczas gdy zwykły `zip` potrafi uszkodzić strukturę aplikacji Qt/PySide6.

---

## 3. Jak działa własny Homebrew Tap?

**Tap** to po prostu repozytorium Git z katalogiem `Casks/` (lub `Formula/`). Dzięki temu, że plik `Casks/video-transcriber.rb` leży w naszym repozytorium, na Macu wystarczą dwa polecenia:
```bash
brew tap <nick>/video-transcriber https://github.com/<nick>/video-transcriber
brew install --cask video-transcriber
```
Przy kolejnych wersjach (`v0.2.0` itd.) aktualizujesz aplikację zwykłym `brew upgrade --cask video-transcriber`.

---

## 4. Pytania kontrolne do powtórki (NotebookLM)

1. Czym różni się **Homebrew Formula** od **Homebrew Cask** i dlaczego dla naszej aplikacji PySide6 wybraliśmy Cask?
2. Dlaczego do pakowania `VideoTranscriber.app` na macOS użyliśmy `ditto` zamiast zwykłego `zip`?
3. Co robi sekcja `postflight` z poleceniem `xattr -cr` w pliku `Casks/video-transcriber.rb`?
4. Jaką rolę pełni `depends_on formula: "ffmpeg"` w pliku Cask?
