# Postęp prac

## GDZIE JESTEŚMY (aktualizuj przy każdym kroku)

- **2026-12-10:** eksperyment z wyłączonym nadawaniem Node-RED: **kolizje potwierdzone** (protokol-geco.md).
  **Etap 2 ZAKOŃCZONY** (71 testów, ruff czysty, test na żywo OK), zacommitowany i wypchnięty za zgodą
  użytkownika („Stage 2: …”). **Przy następnej sesji: zapytać o zgodę na etap 3 i sposób testowania HA.**
- **Etap:** **2 ZAKOŃCZONY** 2026-12-10. Następny: **etap 3** (szkielet integracji). Przed startem ustalić
  z użytkownikiem sposób testowania kodu HA: plan zakładał Dev Container (WSL2 i Docker), a w sesji 3
  użytkownik nie chciał Dockera (ewentualnie testowy HA na RPi). Do sprawdzenia: czy
  `pytest-homeassistant-custom-component` da się zainstalować w `.venv` na Windows (HA oficjalnie nie wspiera
  Windows), albo testy config flow tylko na RPi lub w CI (GitHub Actions, etap 5).
- **Etap 2 (zrobione 2026-12-10):**
  - `geco/stats.py`: `BusStats` (datagramy, ramki, śmieci, CRC, nieznane typy, odpowiedzi z błędem,
    **powtórzone zapytania** (ten sam src i to samo zapytanie < 1 s = kolizje), **zapytania bez odpowiedzi**,
    `requests_by_src`, `responses_by_dst` (3 = Node-RED nadaje), `blocks`: odstępy per rodzaj ramki,
    `as_dict()` do diagnostics).
  - `geco/listener.py`: `GecoListener(store, on_update, source_host, clock)`: `start(host, port)` (port 0 =
    losowy, `listener.port`), `stop()`, `feed(data, addr)` (rdzeń, testowalny bez gniazda),
    `seconds_since_data()` (ciszę sprawdza timer w HA, nie callback), `last_data_at`. Callback raz na
    datagram i tylko przy zmianach; wyjątek w callbacku jest logowany. Niedokończona ramka odrzucana po
    0,25 s przerwy (`FLUSH_GAP`). Nigdy nie wysyła (test na to).
  - `tools/replay.py`: `load_records()`, `async replay(records, host, port, speed)`; `--speed 0` bez przerw,
    `--from/--to`, `--loop`. **Odmawia wysłania na adres inny niż localhost bez `--allow-remote`**
    (żeby nigdy nie trafić w konwerter).
  - `tools/listen.py`: podgląd na żywo przez `GecoListener` (zmiany rejestrów z nazwami i jednostkami,
    statystyka na koniec). Test 2026-12-10 19:30: 354/354 rejestry po 8 s; Node-RED znów nadaje
    (49 odpowiedzi do 3/3 i 15 powtórzeń ekontrol w 74 s).
  - `tools/capture.py` i `tools/analyze.py` na `geco` (`capture.Recorder`: FrameParser i BusStats; raport
    z licznikami zdrowia magistrali i tabelą odstępów).
  - Testy: `tests/test_stats.py`, `tests/test_listener.py` (feed z fixture = wynik RegisterStore; filtr IP;
    ramka dzielona; flush po przerwie; błąd callbacku; UDP na localhost z replay; „nigdy nie wysyła”).
    `pyproject`: `tools` w `pythonpath` testów; ruff wyklucza `claude-memory/`.
  - Opis p76 w registers.py: „co ok. 3 s”.
- **Historia etapu 1:**
  - ~~1.1 CRC i parser ramek~~: zrobione (`custom_components/hewalex/geco/{crc,frame,__init__}.py`,
    `tests/test_crc.py`, `tests/test_frame.py`, 31 testów zielonych, ruff czysty). Na całym nagraniu:
    6098 ramek (w tym 4 ramki błędu z kodem 9), 31 B śmieci, tryb strumieniowy bez strat.
  - ~~1.2 Mapa rejestrów PCCO~~: zrobione: `geco/registers.py` (348 rejestrów: RegType U8/U16/I16/U32,
    Kind NUMBER/ENUM/BITS/SCHEDULE, Register.raw_from()/value_from_raw(), PCCO_REGISTERS, REGISTERS_BY_ADDRESS,
    NO_SENSOR_RAW = -500), `tests/test_registers.py` (43 testy razem). Tabela wygenerowana jednorazowo
    skryptem `claude-memory/dane/gen_registers.py` (z prywatnego flow; HISTORYCZNY: **źródłem prawdy jest
    teraz registers.py**, kolejne poprawki robić ręcznie w registers.py). Angielskie klucze encji
    i tłumaczenia dopiero w etapie 4 (tylko dla wystawianych encji).
    Rozstrzygnięte przez użytkownika: 1046 = rozmrażanie manualne (1 = aktywne); 200–207 = bieg 0–10;
    1264 = ×0,1 °C (znaczenie nieznane); 470 = surowa wartość (może pole bitowe). Mapa: **354 rejestry**
    (po liście ekontrol 2026).
  - ~~1.3 Dekodowanie~~: zrobione: `geco/store.py` (`RegisterStore`: apply(frame, now) zwraca zbiór
    zmienionych adresów; raw/value/updated_at/values; bierze TYLKO 0x50 od sterownika 4/2, od dowolnego
    pytającego). Weryfikacja na całym nagraniu (159 JSON wzorcowych): wszystkie 348 rejestrów znane;
    stałe rozbieżności tylko w 6 znanych błędach Node-RED; pozostałe sporadyczne (czasowe, ±0,1).
  - Fixtures w repo: `tests/fixtures/capture_20261209_cwu_change{.jsonl,-ref.jsonl}` (21:43:30–21:47:30,
    zmiana CWU eko 46 → 42), zanonimizowane narzędziem `tools/make_fixture.py` (numer seryjny → 1234567,
    IP ekontrol → 192.168.1.100, CRC16 przeliczone; sprawdzone, że prawdziwego numeru brak).
  - `tests/test_store.py`: replay fixtures i porównanie z Node-RED. Razem 52 testy zielone.
- Nagranie wzorcowe: `captures/capture-20261209-213412.jsonl` (45 min, 6100 datagramów, 159 JSON wzorcowych).
- **Otwarte pytania do użytkownika:**
  - Czy włączył z powrotem nadawanie Node-RED? Bez niego nie działają jego automaty zapisu (magazyn ciepła,
    CWU, bieg PV), a odczyt w HA przez Node-RED jest co 56,6 s zamiast co ok. 20 s.
  - Tryb aktywny: eksperyment 2026-12-10 potwierdził, że drugi master koliduje z ekontrol. Jeśli kiedyś
    nadajemy (tryb aktywny, etap 6), to tylko zsynchronizowani z ekontrol (okno po odczycie rej. 76).
- **Git:** commity na `main`, push do `origin` (https://github.com/ratajczykmarcin/ha-hewalex).
  Przed commitem sprawdzić, czy nie ma numeru seryjnego (wartość p106 z nagrań), MAC ani e-maila.
  W PowerShell opis commita przekazywać przez plik (`git commit -F plik`), bo here-string na stdin nie działa.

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
- Pierwszy commit `320d245` („Initial project setup…”, 16 plików) wypchnięty na `origin/main`.
  Dodano `.gitattributes` (LF wszędzie). Repozytorium jest publiczne.
- Użytkownik dodał `HA Istniejące/Analiza ramek/Ramki MRA.xlsx` (stara analiza ramek, prywatna).
  Przeanalizowana (openpyxl doinstalowany do `.venv`, nie ma go w requirements_dev). Wnioski w
  analiza-istniejacego-systemu.md (sekcja „Stara analiza użytkownika”) i protokol-geco.md:
  adresy rejestrów bezwzględne, rej. 50–75 = stan sieci ekontrol, dowody na skale 6 z 11 spornych parametrów.
- Zmiany w pamięci po commicie `320d245` czekają na następny commit.
- Użytkownik opisał harmonogram magazynu ciepła (1246 Pn-Pt, 1250 So, 1254 Nd, bit na godzinę) i wyłączył
  w ekontrol godzinę 0 Pn-Pt: **bit 0 = 00–01 potwierdzony** (szczegóły w protokol-geco.md).
  Ostrzeżono użytkownika, że ta zmiana nadpisała wcześniejsze „off” automatu (1246 = godziny 01–23 włączone).
- Drugi test: tylko godzina 14 → 0x00004000. Nagranie 45 min zakończone o 22:19 i przeanalizowane:
  ramka błędu zapisu (0x70/0xC0), nagłówek 0x86, poszlaki kolizji Node-RED z ekontrol, rozstrzygnięcie
  skal (szczegóły w protokol-geco.md i analiza-istniejacego-systemu.md). Etap 0 zakończony.
- Użytkownik potwierdził skale (p1022 = 5,0; p1026 = 2,0; p1048 = 9,0; p1060 = 3,0) i krzywą 2 (to p1192, CO1).
  Ostrzegł, że `multiplier` z listy producenta bywa błędny. Polecił przejść do etapu 1.
- Krok 1.1 zrobiony: biblioteka `geco` (crc, frame: Frame, decode_frame, build_frame, FrameParser,
  parse_frames, FrameError.reason). Testy importują `geco` bezpośrednio (`pythonpath` w pyproject),
  więc nie potrzebują HA. Architektura: `geco` tylko z importami względnymi, bez HA.
- Krok 1.2 (registers.py, 348 rejestrów) i 1.3 (store.py, fixtures, make_fixture.py) zrobione. Etap 1 zakończony,
  52 testy. Zmiany od commita `320d245` NIE są jeszcze zacommitowane (czeka na zgodę użytkownika).
- Użytkownik: p1046 = rozmrażanie manualne (1 = aktywne), p200 = bieg sprężarki 0–10; dodał
  `HA Istniejące/Analiza ramek/ParametryEkontrol2026.txt` (aktualna lista z ekontrol). Porównano ze starą,
  naniesiono do registers.py (teraz **354 rejestry**: koperta pracy 1350–1360, nowe nazwy i bity).
  Testy 52 zielone. p470: decyzja użytkownika: surowa wartość; p1264: ×0,1 °C.
- Na koniec dnia: commit i push wszystkich zmian (etap 1) za zgodą użytkownika.

### 2026-12-10, sesja 4
- Użytkownik wyłączył nadawanie Node-RED i poprosił o 15-min test. Nagranie
  `captures/capture-20261210-185404.jsonl` (18:54–19:09, 1056 ramek, 0 błędów, 16 JSON wzorcowych).
- Porównanie ze starym nagraniem (skrypt w scratchpadzie, na bibliotece `geco`): powtórzenia zapytań
  ekontrol 788/h → 0/h; śmieci i CRC → 0; cykl ekontrol stały 56,6 s; rej. 76 co 3,1 s (nie 1,9 s).
  Wszystkie dawne powtórzenia były mimo poprawnej odpowiedzi widzianej przez konwerter, 96% z nich w ciągu 1 s
  od ruchu Node-RED. **Kolizje Node-RED z ekontrol potwierdzone.** Zapisane w protokol-geco.md.
- Commit `60e78d4` (notatki z eksperymentu) wypchnięty. Użytkownik zgodził się na etap 2.
- Etap 2 zrobiony w całości (szczegóły wyżej, w „GDZIE JESTEŚMY”). Liczniki „powtórzone zapytania” i
  „zapytania bez odpowiedzi” trafiły do `BusStats` (diagnostyka zdrowia magistrali, później diagnostics w HA).
