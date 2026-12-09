# Postęp prac

## GDZIE JESTEŚMY (aktualizuj przy każdym kroku)

- **Etap:** 0. Środowisko gotowe (0.2). Trwa 0.3: nagranie ruchu (dane spływają poprawnie).
- **Następny krok:**
  1. Trwa nagranie `captures/capture-20261209-213412.jsonl` (start 21:34, 45 min, w tle).
     Node-RED wysyła na 192.168.2.210:4196 (surowe) i :4197 (JSON wzorcowy): działa.
  2. Claude: pełna analiza nagrania (`tools/analyze.py`), wstępne wnioski już w protokol-geco.md
     („Obserwacje z nagrań”). Sprawdzić: sklejone datagramy przy dłuższym nagraniu, rejestr 76,
     zapis 50–75 przez ekontrol.
  3. Potem etap 1 (biblioteka `geco`): test dekodowania na tym nagraniu kontra JSON wzorcowy.
- **Otwarte pytania do użytkownika:**
  - Czy zrobić pierwszy commit i push do publicznego repozytorium (bez `HA Istniejące/` i `captures/`)?
  - Tryb aktywny (własne zapytania co ok. 20 s dla wybranych danych): decyzja po analizie nagrań.

## Dziennik sesji

### 2026-12-09, sesja 1
- Rozpoznany cały kod w `HA Istniejące/` (flow Node-RED 286 węzłów, YAML HA, karty, konwerter).
- Odtworzona specyfikacja protokołu: `protokol-geco.md`.
- Opis obecnego systemu i niespójności: `analiza-istniejacego-systemu.md`.
- Wyciągnięte dane: `dane/parametry-z-node-red.txt` (358 parametrów), `dane/dekodery-blokow.txt`.
- Plan działania: `plan.md`.
- Środowisko: Windows 11, brak Pythona i Node w PATH (PowerShell `ConvertFrom-Json` wystarczył do analizy).
- Sprawdzony prior art: brak gotowej integracji HACS dla PCCO (szczegóły w `protokol-geco.md`).
- Nic nie zostało zacommitowane (repozytorium bez commitów; katalog `HA Istniejące/` jest untracked).

### 2026-12-09, sesja 2
- Zmieniono zdalne repozytorium Git na `https://github.com/ratajczykmarcin/ha-hewalex.git`.
- Decyzje użytkownika zapisane w `plan.md` (sekcja „Decyzje”). Najważniejsze: **tylko nasłuch**;
  masterem magistrali jest modem ekontrol (fiz. 1, log. 1); domena `hewalex`; komentarze PL i EN;
  HA OS z Node-RED jako dodatkiem; do produkcyjnego HA nic nie wgrywamy do etapu 5.
- Plan przebudowany pod nasłuch (push, `local_push`, dekodowanie po zakresie start i n, bez interwałów
  odpytywania); opisany sposób testowania (pytest, capture i replay, Dev Container z lokalnym HA, HACS).
- Środowisko sprawdzone: Python tylko 3.9 (Visual Studio, `py -3.9`); HA wymaga 3.14. Brak Dockera i WSL.
  VS Code ma Python, Pylance i debugpy. IP komputera dev: 192.168.2.211 (Ethernet, statyczny),
  192.168.2.210 (Wi-Fi).
- Utworzone: `tools/capture.py` (pasywny zapis UDP do JSONL, rozklejanie ramek, CRC, statystyka cykli,
  opcjonalny port JSON referencyjnego; tylko stdlib, działa na 3.9), `.gitignore` (m.in. `captures/`),
  `.vscode/extensions.json`. capture.py przetestowany lokalnie syntetycznymi ramkami: OK.

### 2026-12-09, sesja 3
- Decyzje: aktualizacja encji od razu po odebraniu danych (ekontrol pyta co ok. 1 min, użytkownik chciałby
  niektóre dane co ok. 20 s, to sprawa trybu aktywnego na później); bez Dockera i drugiego HA (ewentualnie
  testowy HA na RPi); `HA Istniejące/` dodane do `.gitignore`; `claude-memory/` idzie do repozytorium.
  Node-RED (eksport i oryginał) nadaje na magistralę, ale nadawanie nas na razie nie interesuje.
- Zainstalowano Python 3.14.10 (winget, scope user: `%LOCALAPPDATA%\Programs\Python\Python314`),
  `.venv` w projekcie (pytest 9.2.0, ruff 0.17.6). Dodane: `pyproject.toml` (ruff py314, pytest),
  `requirements_dev.txt`, `.vscode/settings.json` (interpreter z `.venv`, ruff jako formatter).
  capture.py dostosowany do 3.14 (ruff czysty). **Odtąd wszystko na Pythonie 3.14.**
- Komputer dev to **VM VirtualBox**. Działający interfejs: `2_Wifi` 192.168.2.210 (bridge).
  `4_StaticIP` (.211) jest odłączony. Zapora Windows wyłączona. Pierwsze nagranie: 0 datagramów, bo
  Node-RED wysyłał na .211; test lokalny potwierdził, że na .210 pakiety dochodzą.
- Użytkownik zmienił adresy na .210 i dane spływają (nagranie od 21:34). Dodano `tools/analyze.py`
  (podsumowanie pliku nagrania, także w trakcie; `--last N`). W capture.py dodano funkcję 0x70 WRITE_RSP.
- Wstępne wyniki: ekontrol czyta te same 14 bloków co ok. 56 s; szczegóły w protokol-geco.md.
