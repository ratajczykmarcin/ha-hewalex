# Postęp prac

## GDZIE JESTEŚMY (aktualizuj przy każdym kroku)

- **2026-12-21: WERSJA STABILNA 1.0.0 wypchnięta** (commity `05e70fe` „Prepare the stable 1.0.0” i
  `1bca009` „Release v1.0.0”, tag `v1.0.0`; kod jak b10). **Wydanie v1.0.0 utworzone przez użytkownika**
  jako stabilne („latest”); wydania v1.0.0b8, b9 i b10 usunięte (tagi zostały). 527 testów.
  Liczba encji (2026-12-21, z katalogu, zgodna z testem `test_entities_and_default_enabled`): **469**
  (273 sensory + 196 binarnych przy T15 jako styk; 274 + 195 przy T15 jako temperatura), domyślnie
  włączonych **63** (62 przy T15 jako temperatura). Z 354 rejestrów: 270 sensorów, 32 binarne, 52 bez
  własnej encji (zasilają 149 encji bitów z 13 rejestrów, 11 programów godzinowych, zegar, alarm itd.).
  Przy następnej sesji: potwierdzić, że Marketplace proponuje 1.0.0 (z betami i bez); dalsze kroki
  z listy kandydatów niżej (przepięcie kart i automatyzacji na nowe encje i usunięcie sensorów MQTT,
  odpytywanie na głównym HA zamiast Node-RED, Multi-host, etap 6: zapis nastaw).
- (Wcześniej tego dnia) **2026-12-21: wersja 1.0.0b8 wypchnięta** (commity `d4f59fd` i `c193b49` „Release v1.0.0b8”, tag
  `v1.0.0b8`): temperatury pokojowe CO1 (komfort, ekonomiczny) domyślnie włączone, z migracją wpisu 1.3
  (szczegóły w dzienniku na dole). Wydanie na GitHubie tworzy użytkownik. 522 testy, ruff czysty.
  Potem **1.0.0b9** (commity `b209022` i `59b74aa` „Release v1.0.0b9”, tag `v1.0.0b9`, push): po
  usunięciu i ponownym dodaniu urządzenia encje domyślnie włączone wracały wyłączone (opis w dzienniku na
  dole). Wydanie na GitHubie tworzy użytkownik. 523 testy. Następnie: zapytać, czy na RPi po b9 encje
  1176/1178 włączyły się same (ok. 30 s po starcie HA).
  Potem **1.0.0b10** (commity `4961856` i `cf66321` „Release v1.0.0b10”, tag `v1.0.0b10`, push):
  interwał i adresy integracji w formularzu dodawania (opis w dzienniku na dole). Wydanie na GitHubie
  tworzy użytkownik. 526 testów. Następnie: zapytać o wrażenia z b10 (formularz dodawania po Ctrl+F5).
- **KONIEC DNIA 2026-12-15. Wersja 1.0.0b7 wydana** (commit `109e658` „Release v1.0.0b7” + tag `v1.0.0b7`,
  wydanie na GitHubie utworzone przez użytkownika; wcześniej tego dnia 1.0.0b6: `5a80526` + tag `v1.0.0b6`).
  521 testów, ruff czysty. Lokalnie niezacommitowane tylko te notatki (`postep.md`).
  Co doszło 2026-12-15 (b6 + b7): „Ostatnie dane” co do sekundy (stan zmienia się co ~3 s → więcej wpisów
  w historii; ewentualnie wyłączyć encję z recordera); README: testowana na PCCO SPLIT 13 kW, oprogramowanie
  sterownika 2u; kreator dodawania: pola „Adres IP konwertera do zapytań” i „Port konwertera do zapytań”
  w pierwszym formularzu (drugi krok usunięty); usunięte „(wielokrotność 32)” z README.
  Przy następnej sesji:
  1. Zapytać o wrażenia z b7: nowy formularz dodawania (po Ctrl+F5), czy opis repozytorium na GitHubie
     zmieniony na „Monitoring pompy ciepła Hewalex” (robi użytkownik, brak `gh` na VM), czy włączył
     *Wejście T15 to styk* na starych wpisach (mają zapisane False), adres IP nadawcy na RPi (puste albo
     192.168.2.122: dane przychodzą przekazane z głównego HA, nie z konwertera).
  2. Kandydaci na dalsze kroki (do ustalenia z użytkownikiem): przepięcie automatyzacji i kart na nowe
     encje i usunięcie sensorów MQTT; tryb odpytywania na głównym HA zamiast Node-RED; sprawdzenie
     Multi-host wyłączonego (zdublowane odpowiedzi); stabilne 1.0.0; etap 6 (zapis nastaw, zakresy z
     `geco/limits.py` sprawdzić na sterowniku: lista Node-RED różni się w 18 nastawach).
- **(Nieaktualne) KONIEC DNIA 2026-12-14. Wersja 1.0.0b5 wydana** (commit `d3ff4e3` „Release v1.0.0b5” + tag `v1.0.0b5`,
  wydanie na GitHubie utworzone przez użytkownika; wcześniej tego dnia 1.0.0b4). 520 testów, ruff czysty.
  Lokalnie niezacommitowane: usunięta pusta linia w sekcji 1.0.0b5 CHANGELOG i te notatki.
  Co doszło 2026-12-14 (b4 + b5): atrybuty rejestru przy każdej encji (`value`, `raw_value`, `adr`, `name`,
  `action`, `b`, `multiplier`, `unit`, nastawy `min`/`max`/`step` z `geco/limits.py`, `form_array`,
  `array_bits_text`, `bit`; stały opis bez historii); port UDP i adres IP nadawcy w opcjach; T15 domyślnie
  styk, encja „Czujnik przepływu S15”; −50/130 °C pokazywane tak jak podaje sterownik (także T12/T13 jako
  termostaty, czujniki termostatu zostają); jednoznaczne nazwy pól (port do odbioru danych, adres IP nadawcy,
  adres i port konwertera do zapytań); interwał ≥ 20 s; README: polska część = wzorzec użytkownika, angielska
  dopasowana, tabela pól, połączenie RS485-2 w szeregu z ekontrol, bez odwołań do Node-RED.
  Przy następnej sesji:
  1. Zapytać o wrażenia z b5 na RPi i głównym HA: atrybuty, nazwy pól (po aktualizacji Ctrl+F5), czy
     włączył *Wejście T15 to styk* na starych wpisach (mają zapisane False), adres IP nadawcy na RPi
     (dane przychodzą z głównego HA 192.168.2.122, nie z konwertera: puste albo .122).
  2. Kandydaci na dalsze kroki (do ustalenia z użytkownikiem): przepięcie automatyzacji i kart na nowe
     encje i usunięcie sensorów MQTT; tryb odpytywania na głównym HA zamiast Node-RED; sprawdzenie
     Multi-host wyłączonego (zdublowane odpowiedzi); stabilne 1.0.0; etap 6 (zapis nastaw, zakresy z
     `geco/limits.py` sprawdzić na sterowniku: lista Node-RED różni się w 18 nastawach).
- **(Nieaktualne) KONIEC DNIA 2026-12-13 (wieczór). Wersja 1.0.0b3 wypchnięta** (commit `a5df4e0` „Release v1.0.0b3” +
  tag `v1.0.0b3`; wcześniej `1c85c49` + tag `v1.0.0b2`). Wersja 1.x z punktami 1–5 gotowa: tryb
  „odpytywanie przy ekontrol” (sprawdzony na żywo z VM i z RPi) i tryb „bez ekontrol” (tylko testy, w UI,
  README i CHANGELOG oznaczony „nie testowane na prawdziwym urządzeniu”). 508 testów, ruff czysty.
  Przy następnej sesji:
  1. Zapytać, czy wydania **v1.0.0b2 i v1.0.0b3** są utworzone na GitHubie jako pre-release (teksty:
     `tools/release.py --notes 1.0.0b2` / `1.0.0b3`). Wieczorem RPi pokazywał jeszcze opis trybu z b2 (ze
     zdaniem o Node-RED): w b3 go nie ma (sprawdzone w tagu), więc RPi miał b2 albo stare tłumaczenia →
     aktualizacja do b3 w Marketplace, restart HA, Ctrl+F5. Sprawdzić w opcjach: pola zamiast suwaków,
     bez gwiazdek, bez zdania o Node-RED.
  2. Stan urządzeń: **RPi** (192.168.2.204) z integracją w trybie „odpytywanie przy ekontrol” (5/4, 20 s),
     wynik 19:00–19:05 dobry (protokol-geco.md). **Node-RED**: odpytywanie bloków wyłączone, została tylko
     zmiana parametrów (zapis na żądanie, bez synchronizacji z ekontrol: możliwa pojedyncza kolizja).
     **Główny HA**: 1.0.0b1 w trybie nasłuchu na porcie 4198 (wyników testu b1 użytkownik jeszcze nie podał).
  3. Kolejne kroki do ustalenia: test b3 na głównym HA (najpierw nasłuch, potem odpytywanie zamiast
     Node-RED); sprawdzenie Multi-host wyłączonego (zdublowane odpowiedzi: ~1 na 180 zapytań z VM, 0 na 154
     z RPi); przepięcie automatyzacji i kart na nowe encje (tabela stara → nowa, zachowanie statystyk przez
     stary `entity_id`), usunięcie sensorów MQTT; stabilne 1.0.0; etap 6 (zapis parametrów w integracji).
  - Analiza kolejnych pomiarów: `tools/analyze_polling.py captures/<nagranie>.jsonl` (odczyty względem
    serii i odstępów, powtórzenia ekontrol, obce zapisy). Nagrywanie biernie z VM:
    `tools/listen.py --duration 300 --quiet --record captures/<nazwa>.jsonl` (bez `--poll` nic nie wysyła).
- **(Nieaktualne, rano 2026-12-13) Etap 5 w toku: beta 1.0.0b1 wypchnięta (commit `c8bd158` „Release
  v1.0.0b1” + tag `v1.0.0b1`).** Lokalnie, NIE wypchnięty: `79a1e2d` (nazwa T7) → wejdzie do 1.0.0b2.
  Przy następnej sesji:
  1. Zapytać, czy użytkownik utworzył wydanie v1.0.0b1 na GitHubie **jako pre-release** (tekst:
     `tools/release.py --notes 1.0.0b1`) i jak poszedł test na **głównym HA**: Node-RED `udp out` na
     adres IP HA, port **4198**; integracja z Marketplace (wybór wersji 1.0.0b1 albo przełącznik
     pre-release repozytorium); w config flow port 4198, pole IP konwertera puste; w opcjach „Wejście T15 to
     styk”. Stare encje MQTT zostają równolegle (bez podmiany nazw). Na RPi: czy przyszły v0.2.1/beta.
  2. Zebrać uwagi z testu, poprawić i wydać **1.0.0b2** (`tools/release.py 1.0.0b2`, pre-release).
  3. Potem decyzje etapu 5: przepięcie automatyzacji i kart na nowe encje (tabela stara → nowa; zachowanie
     statystyk przez nadanie nowej encji starego `entity_id`), usunięcie sensorów MQTT, czy wyłączyć
     zapytania Node-RED (kolizje vs dane co ~20 s). Zapis nastaw zostaje w Node-RED do etapu 6.
- **Stan 2026-12-12:** etap 4 zakończony, v0.2.0 i v0.2.1 wydane (wydania utworzone przez użytkownika),
  na RPi działało przez noc.
- **Stan 2026-12-10:** etapy 0–3 zakończone. **v0.1.0 wydana** (tag + wydanie utworzone ręcznie przez
  użytkownika na GitHubie), zainstalowana na RPi z HACS: ikona widoczna, 9 encji (8 sensorów + Połączenie).
  96 testów zielonych, ruff czysty. Replay na RPi zatrzymany; jutro uruchomić ponownie poleceniem
  z sekcji „Test na RPi” niżej. Notatki z końca dnia zacommitowane i wypchnięte za zgodą użytkownika.
- **Etap 3 (zakończony 2026-12-10):** testy HA lokalnie na Windows, bez GitHub Actions, potem od razu RPi;
  przed RPi README na GitHubie (test instalacji przez HACS i dodawania). Szkielet integracji, testy HA,
  README i LICENSE: commit „Stage 3: …”; ikona i wersjonowanie: commit „Release v0.1.0”.
- **Test na RPi (2026-12-10 20:45):** testowy HA OS na RPi 192.168.2.204 (HA odpowiada na porcie 80, nie
  8123). Replay z VM: `tools/replay.py captures/capture-20261210-185404.jsonl --host 192.168.2.204
  --allow-remote --loop` (prawdziwy numer seryjny, żeby po przejściu na dane z Node-RED urządzenie zostało
  to samo; w polu IP konwertera pusto, bo replay idzie z VM). **Instalacja z HACS przez README i dodanie
  integracji: OK.** Urządzenie, wersje sw/hw, 8 sensorów i Połączenie działają.
  Do poprawy: **brak ikony integracji** → od HA 2026.3 katalog `custom_components/hewalex/brand/`
  (`icon.png` 256×256, `icon@2x.png` 512×512, opcjonalnie `logo.png`; PNG; potwierdzone w kodzie HA
  `components/brands`: logo i dark_* w razie braku biorą icon.png). **Decyzja użytkownika: własna neutralna
  ikona (nie logo Hewalex).** Zrobiona: `tools/make_icon.py` (morska obudowa, biały wentylator,
  pomarańczowe fale ciepła) → `brand/icon.png`, `brand/icon@2x.png`; test `tests/test_brand.py` (92 testy).
  Wydana w v0.1.0.
- **Wersjonowanie (2026-12-10):** `CHANGELOG.md`, `tools/release.py` (bump wersji + `--notes`),
  `tests/test_version.py` (manifest = najnowsza wersja w CHANGELOG), sekcja „Versions and updates” w README.
  Commit „Release v0.1.0” (`a044a44`) + tag `v0.1.0` wypchnięte; **wydanie na GitHubie tworzy użytkownik
  ręcznie** (strona `…/releases/new?tag=vX.Y.Z`, tytuł `vX.Y.Z`, opis z `tools/release.py --notes X.Y.Z`,
  NIE pre-release, bo HACS domyślnie ukrywa pre-release). Na RPi zaktualizowane przez HACS: ikona OK.
  Uwaga: wpisy „niedostępny / rozłączono / połączono” w historii Połączenia o 21:11 to restart HA po
  aktualizacji, nie błąd.
- **Po etapie 4:** wydanie v0.2.0 = pierwszy test powiadomienia o aktualizacji w HA (Ustawienia →
  Aktualizacje); potem dane na żywo przez dodatkowy `udp out` w Node-RED na RPi.
- **Etap 3, co powstało (2026-12-10):**
  - Testy HA w `.venv`: `pytest-homeassistant-custom-component==0.13.375` (HA 2026.10.4, pytest 9.0.3) w
    `requirements_dev.txt`. Wtyczka ładowana z `tests/conftest.py` (`addopts = "-p no:homeassistant"`), po
    zaślepkach `fcntl`/`resource` i wyłączeniu `pytest_socket.disable_socket` na Windows.
    `pythonpath = [".", "custom_components/hewalex", "tools"]`, `asyncio_mode = "auto"`.
    Testy HA w `tests/ha/` (conftest: `records`, `port` (wolny UDP), `entry` (MockConfigEntry, unique_id
    1234567), `send_capture` (replay na localhost i czekanie na listener)).
  - `custom_components/__init__.py` (potrzebny testom HA).
  - Integracja: `manifest.json` (local_push, integration_type device, wersja 0.1.0), `hacs.json` (HA 2026.3.0),
    `const.py`, `coordinator.py` (`DataUpdateCoordinator[frozenset[int]]`: data = zmienione adresy; timer
    co 10 s `async_check_silence` → `async_set_update_error`; wersje sw/hw urządzenia z p102/p104 przez
    `device_id`), `__init__.py` (listener na 0.0.0.0:port, OSError → ConfigEntryNotReady; urządzenie
    Hewalex PCCO, serial = unique_id), `entity.py` (zapis stanu tylko przy zmianie rejestru lub dostępności),
    `sensor.py` (8 sensorów: p130, p132, p156, p300, p200, p322, p318, p320; −500 → unknown; unique_id
    `{serial}_p{adres}`), `binary_sensor.py` (Połączenie, diagnostyczny, zawsze dostępny),
    `config_flow.py` (port + opcjonalny IP źródła → krok postępu do 90 s na p106 → unique_id; błędy
    no_data / wrong_source / no_frames / no_controller_data / cannot_bind / invalid_host; abort przy tym
    samym porcie lub serialu; zamknięcie okna zatrzymuje nasłuch; opcje: timeout w minutach,
    `OptionsFlowWithReload`), `diagnostics.py` (bez p106 i unique_id), `translations/{en,pl}.json`, `icons.json`.
  - HA 2026.10: `device_registry.async_get_device` jest przestarzałe (RuntimeError w testach) → zapamiętany
    `device_id` / `async_get_device_by_identifier`.
  - `README.md` (EN + PL: jak działa, wymagania, ustawienia Waveshare 38400 8N1 UDP, instalacja HACS z
    przyciskami My Home Assistant (hacs_repository i config_flow_start), konfiguracja, encje, diagnostyka),
    `LICENSE` (MIT).
  - Do sprawdzenia później: format wersji p102/p104 (teraz surowe liczby, np. 29954), konflikt portu 4196
    z Node-RED na produkcji (etap 5, migracja).
- **Testowanie HA, sprawdzone 2026-12-10:**
  - VM: VirtualBox, AMD Ryzen 9 9955HX3D, 8 vCPU, 16 GB RAM. Gość NIE ma AMD-V ani SLAT
    (zagnieżdżona wirtualizacja wyłączona), WSL niezainstalowany. W sieci: WSL2 w gościu VirtualBox na AMD
    zwykle nie działa (błąd 0x80370102), nawet z włączonym nested VT. **Dev Container / WSL2 odrzucony.**
  - `pytest-homeassistant-custom-component` 0.13.375 (HA 2026.10.4) instaluje się na Windows z Pythonem 3.14
    bez kompilacji (próba w osobnym venv w scratchpadzie). Działa po 3 obejściach: zaślepki modułów `fcntl`
    i `resource` (HA `runner.py` i `util/resource.py` importują je bez warunku) oraz wyłączenie
    `pytest_socket.disable_socket` (pętla Proactor na Windows tworzy parę gniazd TCP). 4 testy próbne
    (start HA, config flow, sensor, UDP w HA) zielone w ok. 4 s.
  - Niezależnie od systemu: repo musi mieć `custom_components/__init__.py`, a testy muszą importować
    `custom_components.hewalex…` na początku modułu (inaczej wygrywa `testing_config/custom_components`
    wtyczki, bo HA dokłada katalog konfiguracji na początek `sys.path`).
  - Wtyczka przypina pytest 9.0.3 (w `.venv` jest 9.2.0) i ładuje się do każdego uruchomienia pytest.
  - Rekomendacja: testy HA lokalnie na Windows (z obejściami) + GitHub Actions na Linuksie jako wzorzec
    (wcześniej niż w etapie 5) + RPi z HA OS do testów na żywo przed produkcją.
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
- Commit „Stage 2: …” (`16ad43e`) wypchnięty. Użytkownik po powrocie włączył nadawanie Node-RED (live test
  listenera pokazał znów odpowiedzi do 3/3 i powtórzenia ekontrol).
- Etap 3: sprawdzone środowiska testów HA (szczegóły wyżej). Decyzja: testy HA na Windows, bez GitHub
  Actions, od razu RPi. Szkielet integracji, testy HA, README (EN + PL) i LICENSE: commit „Stage 3: …”
  (`0a03225`).
- Test na RPi (HA OS 192.168.2.204, HA na porcie 80): instalacja z HACS przez README i dodanie integracji
  OK. Brak ikony → katalog `brand/` (HA 2026.3+), własna neutralna ikona (decyzja użytkownika).
- Wersjonowanie: decyzja użytkownika: wydania tworzy ręcznie na GitHubie. CHANGELOG, `tools/release.py`,
  commit „Release v0.1.0” (`a044a44`), tag `v0.1.0`; użytkownik utworzył wydanie i zaktualizował RPi:
  ikona widoczna.
- Decyzja użytkownika: w etapie 4 **wszystkie** encje z nazwami PL i EN (ok. 555 tekstów: 354 nazwy,
  61 stanów enum, 140 bitów). Projekt encji zapisany w plan.md (do potwierdzenia na starcie sesji 5).
- Koniec dnia: replay na RPi zatrzymany.

### 2026-12-12, sesja 5
- Użytkownik wkleił odpowiedź innego czatu o nazwie „Hewalex” (znak towarowy). Analiza: używanie nazwy
  producenta do wskazania zgodności jest typowe (większość integracji HA nazywa się jak marka) i co do zasady
  dozwolone, o ile nie sugeruje oficjalności; nie znaleziono reguły HA/Marketplace o nazwach (jedyna
  potwierdzona: integracje spoza HA nie mogą używać grafik Home Assistant). Rada „domena ha-hewalex /
  hewalex-heatpump” jest błędna: HA nie dopuszcza „-” w domenie (sprawdzone `valid_domain`), a zmiana domeny
  psuje instalacje. Rekomendacja: domena `hewalex` bez zmian; nazwa wyświetlana „Hewalex (unofficial)”
  (manifest + hacs.json); zastrzeżenie w README (EN i PL); ikona neutralna (już jest); opis repo na GitHubie
  z „unofficial” (robi użytkownik). Czeka na decyzję użytkownika.
- Ikona w HACS przed instalacją: potwierdzone w kodzie HA (`components/brands`): katalog `brand/` jest czytany
  tylko dla zainstalowanej integracji; przed instalacją obraz idzie z CDN `home-assistant/brands`, gdzie nie ma
  `hewalex` → zaślepka. Normalne dla integracji spoza HA. Ewentualnie PR do `home-assistant/brands`
  (`custom_integrations/hewalex/`), nie wiadomo, czy nadal przyjmują; rekomendacja: nie teraz.
- Do sprawdzenia: od HA 2026.11 HACS jest wbudowany jako „Marketplace” (źródła prasowe); README mówi „HACS”.
- **Decyzje użytkownika (sesja 5):** nazwa wyświetlana **„Hewalex (custom integration)”** (manifest + hacs.json;
  domena `hewalex` bez zmian); zastrzeżenie „projekt nieoficjalny” na górze README (EN i PL). Na RPi jest
  **Marketplace** (HACS wbudowany) → README mówi „Marketplace (HACS)”, bez dokładnych ścieżek menu (nieznane).
- README: pełne ustawienia konwertera Waveshare RS485 TO ETH (B) fw V1.452 z prywatnych zrzutów
  (`HA Istniejące/Konwerter/`, bez IP/MAC): UDP, 38400 8N1, flow None, Protocol None; Framing Rule (Vircom):
  Max Interval 3 ms, Max Frame Length 1300 B; Multi-host: Enable Yes, Instruction Time out 224 ms (×32),
  RS485 Conflict Time Gap 20 ms (wykrywanie konfliktu); IP mode Static, Dest. Mode Dynamic, No-Data-Restart
  Disable, Keep Alive 60 s. Znaczenia Dest. Mode i Multi Dest-IP nie potwierdzono w dokumentacji Waveshare
  (pomysł do sprawdzenia: Multi Dest-IP jako drugi odbiorca, np. RPi, bez przekazywania przez Node-RED).
- Najdłuższa ramka w nagraniach: 80 B (najdłuższy datagram 94 B); poprawione w README i listener.py.
- Komunikat no_frames wskazuje też Protocol None. CHANGELOG [Unreleased] uzupełniony. Zacommitowane i wypchnięte
  za zgodą użytkownika; **nowa nazwa trafi do użytkowników z wydaniem v0.2.0** (decyzja użytkownika).
- **Etap 4 rozpoczęty (zgoda użytkownika 2026-12-12).** Ustalenia: T12 i T13 jako termostat wykrywane
  automatycznie z p1450 / p1122 (gdy ≠ 0: sensor temperatury niedostępny, czujnik dwustanowy „termostat”
  dostępny; grzanie przy zwarciu dla 2 i 4, przy rozwarciu dla 1 i 3); T15 jako styk: opcja w ustawieniach
  integracji (domyślnie temperatura; on = zwarcie, jak w Node-RED). Flagi PV p432, magazyn p433, CWU p1160,
  goście p464: on gdy > 0 (jak w YAML). Stan algorytmu p196: sensor enum „stan pracy” (priorytet: CWU, CO,
  PC wyłączona, gotowość) + atrybut z aktywnymi flagami + czujniki bitów. Programy godzinowe: 11 grup
  (10 × Pn-Pt/So/Nd + tryb cichy 1136). Zegar p120–p127: jeden sensor timestamp.
- **Etap 4, kroki 4.1–4.3 zrobione (niezacommitowane):** `catalog.py` (Spec dla 354 rejestrów: 269 sensor,
  32 binary, 53 hidden; STATE_SETS z kluczami stanów EN; BITS 149 bitów w 13 rejestrach; SCHEDULES 11 grup;
  ROOM_INPUTS {152: 1450, 154: 1122}; EXTRA; `translations(lang)`), `tools/gen_translations.py` (sekcja
  `entity` w en/pl.json; `--check`), `entity.py` (watch/required), `sensor.py` (liczbowe z klasą z jednostki,
  enum, stan pracy, czas sterownika), `binary_sensor.py` (połączenie, flagi >0, bity, Alarm zbiorczy,
  programy „aktywny teraz” wg zegara p123/p124, termostaty T12/T13, styk T15), opcja `t15_contact`,
  usuwanie nieaktualnych encji z rejestru (`coordinator.unique_ids`). Klucze tłumaczeń: `p{adres}`,
  bity `p{adres}_{bit}`. Ruff: wyjątki E501/RUF001 dla catalog.py. 96 testów zielonych.
  Dalej: 4.4 testy nowych encji, README/CHANGELOG, potem RPi i wydanie v0.2.0.
- **Etap 4, krok 4.4 zrobiony:** testy `tests/test_catalog.py` (katalog = mapa rejestrów, stany, bity,
  programy, unikalne nazwy, te same klucze EN/PL, tłumaczenia aktualne) i `tests/ha/test_entities.py`
  (lista encji i domyślne włączenie = katalog; wartości z nagrania: p128 normal, stan pracy heating, zegar,
  termostat T12 on przy p1450 = 2, T13 21,2 °C, bity p208, alarm, program magazynu; tryb „rozwarcie
  grzanie”; program wg zegara; alarm z listą; opcja T15 z usunięciem starej encji; przeładowanie;
  sprzątanie encji z 0.1.0). Fixture `all_entities_enabled` (patch Entity.entity_registry_enabled_default).
  **468 testów zielonych.**
- Znalezione i naprawione w etapie 4: (1) **p123 dzień tygodnia: 0 = poniedziałek** (nie niedziela);
  (2) **przeładowanie wpisu kończyło się SETUP_RETRY „adres zajęty”**, bo gniazdo zamyka się w kolejnym
  obiegu pętli → `GecoListener.async_stop()` czeka na `connection_lost`; używane w `async_unload_entry`
  i w config flow.
- README (sekcja Entities / Encje) i CHANGELOG uzupełnione. **Wydanie v0.2.0: `tools/release.py 0.2.0`,
  commit „Release v0.2.0” i tag `v0.2.0` wypchnięte za zgodą użytkownika (2026-12-12); wydanie na GitHubie
  tworzy użytkownik ręcznie.** Następnie: test aktualizacji (Ustawienia → Aktualizacje) i encji na RPi
  (replay: polecenie w sekcji „Test na RPi”; sprawdzić termostat T12, opcję T15, liczbę encji).
- **Uwaga do wydania v0.2.0:** commit `651e99c` (tag `v0.2.0`, wypchnięty) ma przez pomyłkę opis poprzedniego
  commita („Unofficial-project notice, …”), bo zapis nowego commit-msg.txt się nie udał (plik zmieniony od
  odczytu), a commit poszedł bez sprawdzenia. **Naprawione za zgodą użytkownika:** amend z opisem
  „Release v0.2.0” + force-push `main` i tagu `v0.2.0` (2026-12-12). Na przyszłość: przed `git commit -F`
  sprawdzić, że plik opisu został zapisany (i czytać go przed nadpisaniem).
- Koniec dnia 2026-12-12: notatki w commicie wydania.

### 2026-12-13, sesja 6
- Użytkownik utworzył wydanie v0.2.0 na GitHubie; na RPi działało przez noc. Zauważył brak daty/godziny
  i zapytał o wersję oprogramowania „2u” z portalu.
- Zrobione (niezacommitowane): `geco.format_version()` (liczba + litera ASCII; p102 = „2u”, p104 = „3a”)
  w danych urządzenia i encjach p102/p104 (`Spec.version`, `HewalexVersionSensor`); „Czas sterownika”
  domyślnie włączony; migracja wpisu 1.1 → 1.2 (`async_migrate_entry`, `MINOR_VERSION = 2`) włącza go w
  istniejących instalacjach, jeśli wyłączyła go integracja (nie użytkownik). Testy: 475 zielonych.
  README i CHANGELOG uzupełnione. **Wydanie v0.2.1: commit „Release v0.2.1” i tag `v0.2.1` wypchnięte za
  zgodą użytkownika (2026-12-13); wydanie na GitHubie tworzy użytkownik.**
- Wersje beta (decyzja użytkownika: dodać obsługę): `tools/release.py` przyjmuje `X.Y.ZaN/bN/rcN`
  (porządek a < b < rc < stabilna), beta ma własną sekcję w CHANGELOG, a wersja stabilna łączy sekcje
  wszystkich swoich bet (+ „Unreleased”) i usuwa je; odnośniki: stabilna vs poprzednia stabilna, beta vs
  poprzednie wydanie. Parser `Changelog` (test: prawdziwy plik bez zmian po parse/render). Na GitHubie
  beta = „Set as a pre-release”; w HA trafia tylko przy włączonym przełączniku pre-release repozytorium
  (encja switch HACS, domyślnie wyłączona). Proponowany podział: RPi z betami, produkcja tylko stabilne.
  README zaktualizowane. Zacommitowane i wypchnięte za zgodą użytkownika (bez nowego tagu).
- Prośba użytkownika: „Czas sterownika” pokazywał „41 sekund temu” (znacznik czasu HA na listach jest
  względny) i zmieniał się co ok. 57 s. Zmiana: sensor tekstowy „RRRR-MM-DD GG:MM” (bez device_class, nie
  diagnostyczny), `CLOCK_REGISTERS` = (120, 121, 122, 124, 125) bez sekund i dnia tygodnia, więc stan
  zmienia się najwyżej raz na minutę (test: sama zmiana sekund nie zgłasza stanu). 478 testów zielonych.
  CHANGELOG [Unreleased] i README uzupełnione. **Zacommitowane lokalnie, NIE wypchnięte (decyzja
  użytkownika); bez podbicia wersji i tagu.** Wydanie (np. v0.2.2) i push dopiero na prośbę użytkownika.
- **Porównanie ze starym YAML (prośba użytkownika, 2026-12-13):** 56 encji pompy (bez 4 statusów zapisu
  Node-RED): 50 z pełnym odpowiednikiem; „Stan” p196 → „Stan pracy” + atrybut flags; S15 → styk T15 (opcja).
  Uzupełnione braki: sensor numeru seryjnego p106 (diagnostyczny, włączony), „Ostatnie dane” (`last_data`,
  czas ostatnich danych co do minuty, zawsze dostępny; odpowiednik „Last update”), p1162 jako enum
  (brak / CO / inst. CO, jak w starym YAML), atrybut `value` w sensorach enum (zamiast „... - wartość”),
  jednostka EV1/EV2 tłumaczona („kroki”/„steps”, `Spec.unit` → `unit_of_measurement` w tłumaczeniach).
  Różnice zostawione: termostat T12 bez device_class (stary: cold), nastawy bez state_class.
  **Pytanie otwarte:** T7 (p142) stary YAML: „powrót z instalacji CO”, alarm S07: „powrotu obiegu CO1”,
  nazwa rejestru: „wlot wody CWU do skraplacza” → u nas wg rejestru; zapytać użytkownika.
- Wydanie **1.0.0b1** (beta, decyzja użytkownika): test na głównym HA obok starych encji MQTT; Node-RED
  przekaże ramki na port 4198 (adres HA); w integracji pole IP konwertera puste; opcja T15 = styk.
  Commit „Release v1.0.0b1” + tag `v1.0.0b1` wypchnięte (z nim lokalny commit z czasem sterownika);
  wydanie na GitHubie jako pre-release tworzy użytkownik.
- T7 (p142): na sterowniku „Temp. powrotu z CO1 / wlot DZ z GEO”, w portalu name_chart „temp. powrót z
  instalacji CO- T7”. **Decyzja użytkownika: nazwy jak w wersji podstawowej** → „Temperatura powrotu z
  instalacji CO (T7)” / „Heating return temperature (T7)”. Inne nazwy porównane: różnice tylko stylistyczne.
  CHANGELOG [Unreleased]. Zacommitowane lokalnie, NIE wypchnięte (decyzja użytkownika); do bety 1.0.0b2.
- Koniec dnia 2026-12-13: notatki zapisane w `claude-memory/` (niezacommitowane); lokalny commit `79a1e2d`
  czeka na push razem z betą 1.0.0b2.

### 2026-12-13, sesja 6 (cd.): wersja 1.x z nadawaniem
- Użytkownik chce w 1.x: (A) dodatkowe odpytywanie sterownika przez integrację przy obecnym ekontrol (jak dziś
  Node-RED) i (B) tryb bez ekontrol (integracja jedynym masterem). Zgoda na zmianę zasady „tylko słucha” na
  „domyślnie tylko słucha; nadaje wyłącznie w trybie włączonym przez użytkownika” (CLAUDE.md, plan.md).
  Plan punkt po punkcie w plan.md („Wersja 1.x”). Start: punkt 1 (mechanizm nadawania + symulator).
- **Punkt 1 (1.x) zrobiony (niezacommitowany):** `geco/poller.py`: `read_request()` (adres 3/3 → 4/2),
  `EkontrolSync` (okno po odpowiedzi na odczyt rej. 76 do `last_poll + poll_period - guard`; pomijanie serii
  ekontrol trwającej i przewidywanej (`series_start + cycle_period`); nauka okresów tylko z odstępów ±30%;
  ekontrol nieobecny po 10 s ciszy → wystarczy cicha magistrala), `Poller` (po jednym zapytaniu, timeout
  0,3 s, 1 ponowienie, `poll_once`, `run` co `interval`, `PollerStats`). Listener: `add_frame_handler()`,
  `send()` (z gniazda nasłuchu), `sent_datagrams`. `PCCO_READ_BLOCKS` (14 bloków ekontrol, wszystko poza 76),
  `RegisterStore.snapshot()`. `tools/simulator.py`: konwerter + sterownik na localhost (odpowiedzi z kopii
  rejestrów, odgrywanie ekontrol, model zajętości magistrali do końca odpowiedzi, dziennik kolizji).
  `tests/test_poller.py` (9 testów, w tym 0 kolizji z odgrywanym ekontrol w skali 1:6). pytest `timeout = 120`.
  487 testów zielonych. Wnioski z debugowania: (1) model symulatora musi zwalniać magistralę po odpowiedzi;
  (2) okres rej. 76 nie może się uczyć z przerw (za długie okna = kolizje).
- **Następny: punkt 2** — test konwertera na żywo (za zgodą i pod nadzorem użytkownika): jedno zapytanie
  odczytu z VM do konwertera; sprawdzić, dokąd idą dane (Dest. Mode „Dynamic”: do ostatniego nadawcy?),
  czy Node-RED w HA nadal je dostaje. Potrzebne narzędzie `tools/probe.py` (tylko odczyt, jawna flaga).
- **Punkt 2, pierwsza próba (2026-12-13 15:56):** Node-RED: wysyłanie wyłączone. Probe wysłał 1 zapytanie
  (blok 100, adres 5/4) do 192.168.2.102:4196, ale na VM nie dochodził żaden ruch (także przed wysłaniem),
  bo **VM ma teraz adres 192.168.2.89** (interfejs Ethernet2; jest też Ethernet0 192.168.29.133), a Node-RED
  przekazuje na 192.168.2.210. Wynik niejednoznaczny; poszlaka: po wysłaniu przez 30 s nic nie przyszło też
  bezpośrednio z konwertera (przy „ostatni nadawca” przyszedłby ruch ekontrol w ~3 s). Probe poprawiony:
  bez widocznego ruchu nie nadaje (chyba że `--allow-silent`). Adres integracji: 5/4 (decyzja: „numer dalej”
  niż Node-RED 3/3; fiz. 4 zajęty przez sterownik). Port konwertera (Device Port 4196) ma być w konfiguracji.
- **Punkt 2 zrobiony (2026-12-13 15:59):** VM 192.168.2.89 dostaje ruch od Node-RED; probe (adres 5/4):
  sterownik odpowiada; konwerter („Dynamic”) dalej wysyła do HA, nie do nadawcy. 1 powtórzenie ekontrol w 44 s,
  1,8 s po naszym zapytaniu (do sprawdzenia w punkcie 3). Szczegóły: protokol-geco.md. CLAUDE.md: nowy adres VM.
  Wysyłanie w Node-RED użytkownik może włączyć z powrotem. **Następny: punkt 3** (tryb A w integracji:
  opcje tryb / IP i port konwertera / interwał / adres 5/4; poller zsynchronizowany z ekontrol; diagnostyka;
  potem długi pomiar na żywo przy wyłączonym wysyłaniu Node-RED).
- **Punkt 3 (kod) zrobiony, niezacommitowany:** opcje integracji: `polling` (off / with_ekontrol, SelectSelector
  z tłumaczeniem `selector.polling`), `converter_host` (wymagany przy odpytywaniu), `converter_port` (4196),
  `poll_interval` (20 s, 10–3600), `poll_phys`/`poll_log` (5/4; fiz. 1 i 4 zabronione → błąd address_taken).
  `__init__`: `make_sync()` (do podmiany w testach), `_start_polling()` (Poller + EkontrolSync jako background
  task wpisu), zatrzymanie w `async_unload_entry` przed zamknięciem gniazda. `EkontrolSync`: po starcie nie
  nadaje, dopóki nie zobaczy ekontrol (albo minie presence_timeout 10 s). Diagnostyka: sekcja `polling`
  (statystyki, adres, stan ekontrol); IP konwertera redagowane. Testy: `tests/ha/test_polling.py` (tryb
  domyślny nie wysyła ani jednej ramki; pełny scenariusz z symulatorem: 14 odpowiedzi, 0 kolizji, zatrzymanie
  po zwolnieniu), walidacja opcji, nauka po starcie. 491 testów. `tools/listen.py --poll IP:port
  --i-know-this-transmits` (+ `--interval --src --quiet --record`, stan magistrali co minutę). Próba z
  symulatorem przy prawdziwym rytmie: 42/42 odpowiedzi, 0 powtórzeń ekontrol, cykl 1,3 s.
- **Następny krok: długi pomiar na żywo z VM** (Node-RED: wysyłanie wyłączone): `tools/listen.py --poll
  192.168.2.102:4196 --interval 20 --duration 900 --quiet --record captures/poll-….jsonl
  --i-know-this-transmits`; cel: `repeated_requests` ≈ 0 (bez drugiego mastera 0/15 min; z Node-RED ~800/h).
- **Pomiar na żywo nr 1 (16:17, ~3 min, przerwany):** 18 powtórzeń ekontrol, 5 timeoutów (szczegóły i wnioski
  w protokol-geco.md: nadawanie tuż po odpowiedzi na rej. 76 wywołuje powtórzenia ekontrol po 0,30/0,41 s;
  margines serii za mały). **Poprawki `EkontrolSync`:** okno od `last_poll + after_poll` (0,6 s) do
  `last_poll + poll_period - guard` (0,4 s); `_Periodic` dla serii (blok 100, 56,6 s, 4,5 s) i zapisu ekontrol
  (blok 50, 61,7 s, 0,3 s) omijanych z `event_guard` 1 s; `activity_hold` 1 s po każdym zapytaniu ekontrol
  innym niż 76; nauka po starcie: najpierw obecność ekontrol (10 s), potem jedna seria i jeden zapis (≤ 70 s);
  duplikaty serii liczone względem okresu (0,25 × okres), długość serii tylko w jej trakcie. Symulator:
  wrażliwość ekontrol (`ekontrol_repeats`: nasze zapytanie < 0,35 s po odpowiedzi dla ekontrol), zapisy
  ekontrol, dziennik kolizji „kto z kim”. Test HA tylko funkcjonalny (unikanie kolizji w tests/test_poller.py).
  493 testy. Próba z symulatorem w prawdziwym rytmie: minuta nauki, potem 56/56, 0 kolizji.
- **Następny krok:** pomiar na żywo nr 2 (Node-RED: wysyłanie wyłączone), 10–15 min; pierwsza minuta to nauka.
- **Pomiar na żywo nr 2 (16:44–16:59, 15 min): sukces.** 610/610 odpowiedzi, 0 timeoutów, zero kolizji
  (0 zniekształceń, 0 NAK, 0 CRC). 132 powtórzenia ekontrol = jego reakcja na drugiego mastera (ponawia najbliższe
  zapytanie), nie kolizje. Szczegóły: protokol-geco.md. **Punkt 3 zakończony**, zacommitowany lokalnie (bez push).
- **Pełny odczyt w jednym odstępie (decyzja użytkownika 2026-12-13, kod niezacommitowany):** ekontrol ponawia
  najbliższe zapytanie po każdym odstępie z obcym ruchem (≈ 2 powtórzenia na zajęty odstęp), więc cykl ma zajmować
  jeden odstęp. `Poller.request_time` (średnia krocząca czasu zapytanie→odpowiedź + quiet_gap), `poll_once()`
  czeka na okno z czasem ≥ bloki × request_time + transaction (max 0,95 × `EkontrolSync.window_length`),
  `PollerStats.last_cycle_windows` (też w diagnostyce i w `listen.py`: „in N gap(s)”), diagnostyka
  `request_time_s`. Test skalowany: każdy odczyt w 1 odstępie. 493 testy. Symulator w prawdziwym rytmie:
  cykl 1,3 s w 1 odstępie, 0 kolizji. **Następny: pomiar na żywo nr 3** (Node-RED: wysyłanie wyłączone,
  ~10 min); oczekiwane ~2 powtórzenia ekontrol na cykl (~360/h przy 20 s zamiast ~528/h), 1 odstęp na cykl.
- **Pomiar na żywo nr 3 (17:27–17:37): sukces.** 406/406, 0 timeoutów, każdy cykl w 1 odstępie (1,4–1,5 s),
  powtórzenia ekontrol ~360/h (było ~528/h). Szczegóły i 3 zdublowane odpowiedzi (podejrzenie: Multi-host
  konwertera): protokol-geco.md.
- **Harmonogram względem serii ekontrol (pomysł użytkownika, kod niezacommitowany):** `EkontrolSync.last_full_read`
  (start serii, gdy ostatni blok dostał odpowiedź), `Poller.reads_between_series()`, `Poller.next_poll_at(now)`,
  `run()` bez odejmowania czasu nauki (naprawia podwójny cykl po starcie). Diagnostyka: `reads_between_series`;
  `listen.py` pokazuje plan. Test HA: interwał 1,5 s (przy serii co 3 s: 1 odczyt między seriami). 497 testów.
  **Następny:** próba na symulatorze, potem pomiar na żywo nr 4 (za zgodą), commit lokalny.
- **Pomiar na żywo nr 4 (18:00–18:10): sukces.** 19 cykli, 266/266, magistrala czysta, powtórzenia ekontrol ~234/h,
  odczyty ~19 s i ~38 s po serii. Poprawka `request_time` (wysłanie→wysłanie) po jednym cyklu w 2 odstępach;
  test scenariusza sprawdza, że szacunek pokrywa rzeczywisty odczyt. 497 testów. **Zacommitowane lokalnie
  (b2fe78a), bez push; main wyprzedza origin o 4 commity** (79a1e2d, ac37448, f22b8d1, b2fe78a).
  **Następny: punkt 4** (tryb bez ekontrol: integracja jedynym masterem), potem punkt 5 (README z trybami,
  ustawieniami i objaśnieniem diagnostyki, uwaga o Multi-host konwertera; beta 1.0.0b2).
- **Punkt 4 (tryb B „bez ekontrol”) zrobiony, niezacommitowany (2026-12-13):** użytkownik nie może go
  sprawdzić na prawdziwym urządzeniu, więc tylko testy i adnotacja „nie testowane na prawdziwym urządzeniu”
  (wybór trybu, opisy pól, postęp w config flow, README EN/PL „Modes”/„Tryby pracy”, CHANGELOG Unreleased).
  Config flow: pole trybu w kroku `user`, krok `converter` (IP i port konwertera) dla trybów z odpytywaniem,
  w trybie B `_async_query_serial` (10 s nasłuchu → `ekontrol_present` bez nadawania, inaczej odczyt bloku
  100, `no_answer` wraca do kroku konwertera). `__init__`: odpytywanie w obu trybach, ostrzeżenie w logu,
  gdy w trybie B słychać ekontrol. Opcje: `interval_too_long`. Diagnostyka: `mode`;
  `reads_between_series` = None, gdy serii nie słychać. README: opis diagnostyki i Multi-host zaktualizowany.
  505 testów. **Zacommitowane lokalnie (468001e), bez push; main wyprzedza origin o 5 commitów.**
  **Następny: punkt 5** (przegląd README całościowo, uwaga o Multi-host konwertera i zdublowanych
  odpowiedziach, wydanie beta 1.0.0b2 przez tools/release.py; push i wydanie za zgodą użytkownika).
- **Punkt 5 przygotowany (2026-12-13), niezacommitowany:** README przejrzane (status „beta 1.0”, schemat
  w obie strony, Device Port w tabeli konwertera, wynik ~230 powtórzeń/h, uwaga o Multi-host i zdublowanych
  odpowiedziach ~1 na 180 zapytań, nowe błędy config flow, narzędzia nadające tylko z
  `--i-know-this-transmits`, simulator.py). `tools/release.py 1.0.0b2`: manifest 1.0.0b2, sekcja CHANGELOG
  [1.0.0b2] - 2026-12-13. 505 testów. **Wydane: commit 1c85c49 „Release v1.0.0b2”, tag v1.0.0b2, push
  main + tag (2026-12-13).** Wydanie na GitHubie (pre-release) tworzy użytkownik z tekstu
  `tools/release.py --notes 1.0.0b2`.
- **Następne (do ustalenia z użytkownikiem):** test 1.0.0b2 na głównym HA (najpierw tryb „tylko nasłuch”,
  potem odpytywanie przy ekontrol po wyłączeniu wysyłania w Node-RED i zastąpieniu go integracją);
  ewentualnie sprawdzenie Multi-host wyłączonego (zdublowane odpowiedzi); podmiana nazw encji ze starej
  konfiguracji; później stabilne 1.0.0.
- **Po 1.0.0b2 (uwagi użytkownika ze zrzutu opcji):** adres fizyczny (1–254) i czas do niedostępności (1–60)
  były suwakami (HA robi suwak z liczby z zakresem < 256), a pola wymagane miały niejasną gwiazdkę. Teraz
  wszystkie liczby to `NumberSelector` w trybie BOX (`_number()` w config_flow.py), wszystkie pola
  `vol.Optional` z domyślną wartością (adres IP konwertera sprawdzany w kodzie); test serializuje formularze
  przez `probatio.to_field_list` (HA 2026.10 nie używa już voluptuous_serialize). CHANGELOG Unreleased.
  Niezacommitowane.
- **Test 1.0.0b2 na RPi (19:00–19:05):** tryb przy ekontrol działa w HA tak jak z VM: 11 cykli, 154/154,
  1 odstęp na cykl, odczyty ~19 s i ~39 s po serii, ~2 powtórzenia ekontrol na cykl, magistrala czysta.
  Szczegóły: protokol-geco.md. Poprawki formularzy (pola zamiast suwaków, bez gwiazdek, krótszy opis trybu)
  nadal niezacommitowane.
- **Wydane 1.0.0b3 (2026-12-13):** commity 83466f1 (formularze) i a5df4e0 „Release v1.0.0b3”, tag v1.0.0b3,
  push. Wydanie na GitHubie (pre-release) tworzy użytkownik. **Następny:** użytkownik aktualizuje RPi do b3
  i sprawdza formularz opcji (pola zamiast suwaków, bez gwiazdek); potem test na głównym HA.
- **2026-12-14: atrybuty, port w opcjach, T15 domyślnie styk (niezacommitowane).** Decyzje użytkownika:
  (1) atrybuty encji jak w Node-RED, te same klucze, tylko pola z treścią: `value`, `adr`, `name`, `action`,
  `b`, `multiplier`, `unit`; nastawy `min`/`max`/`step`; `form_array` (lista, a przy wartościach nie po
  kolei słownik "wartość"→tekst); `array_bits_text`; bity `bit`; encje z kilku rejestrów (zegar, programy,
  alarm) listy `adr`/`name`/`value`. Bez pól formularzy portalu (form, color, name_chart, adradd, typeOfAdr,
  multi, format, fixed, valueBy, dt). Dane z poprawionej listy integracji; zakresy w `geco/limits.py`
  (155 nastaw) z listy portalu 2026 (`HA Istniejące/Analiza ramek/ParametryEkontrol2026.txt`), dla p1362
  z Node-RED; Node-RED różni się w 18 nastawach (np. max 65 zamiast 75 °C) → sprawdzić przed zapisem
  (etap 6). Stały opis bez historii (`_unrecorded_attributes`). Moduł `attributes.py`. Połączenie i Ostatnie
  dane bez atrybutów (nie są rejestrami). (2) Port UDP i filtr IP **w opcjach** (koło zębate), zapis do
  `entry.data`; przy zmianie samego portu jawne `async_schedule_reload` (HA przeładowuje tylko przy zmianie
  opcji); błędy `port_taken`, `cannot_bind`, `invalid_host`. (3) `DEFAULT_T15_CONTACT = True` dla nowych
  instalacji; istniejące wpisy mają zapisane False i go zachowują (bez migracji). README, CHANGELOG
  Unreleased, 519 testów.
- **2026-12-14 (cd.):** −50,0/130,0 °C na wejściach T1–T16 pokazywane tak jak podaje sterownik, a nie jako
  „nieznane” (decyzja użytkownika; usunięte `CONTACT_CAPABLE`, stary test zastąpiony nowym). Użytkownik sam
  poprawił polską część README (status „Tylko odczyt.”, „Jak to działa”, wymagania bez ekontrol, krótszy
  wstęp ustawień konwertera i Max Interval); angielską dopasowałem 1:1, bez nowych sekcji (uwaga
  użytkownika: README był niezrozumiały, nie robić chaosu). Dopisane w obu: konwerter podłączony do portu
  **RS485-2** sterownika w szeregu z modułem ekontrol. 519 testów. Niezacommitowane.
- **2026-12-14 (cd. 2):** T12/T13 w trybie termostatu też pokazują temperaturę ze sterownika (−50,0/130,0),
  czujniki *Termostat pokojowy* zostają (decyzja użytkownika). Schemat w angielskim README jako łańcuch:
  G-426 (port RS485-2) → ekontrol → konwerter → HA (użytkownik napisał „ekolan”; w README zostaje nazwa
  „ekontrol”, „eko-lan” w notatkach to nazwa portalu). README PL/EN i CHANGELOG uzupełnione. 519 testów.
  Niezacommitowane; czeka pytanie o commit i wydanie 1.0.0b4.
- **2026-12-14 (cd. 3), README:** część polska = wersja użytkownika (wkleił ją, bo jego zapis się nadpisał)
  + tylko poprawki wymagane dzisiejszymi zmianami: RS485-2, wiersz „Device IP” (z jego notatki w tabeli),
  zdanie o opcjach (port/IP, T15), T12/T13, T15, krótki punkt o atrybutach (zamiast zdania o `value`
  z literówką), dwie kropki. Usunął: „Wersje i aktualizacje”, akapity o kolizjach/Multi-host/pozostałych
  ustawieniach, akapit po tabeli trybów, szczegóły diagnostyki. Część angielska przepisana 1:1 do polskiej
  (bez tych sekcji; schemat łańcuchowy i „Development” tylko po angielsku). **Zasada: polska część README
  jest wzorcem użytkownika; angielską dopasowywać do niej, nie rozbudowywać.** Commit/wydanie: użytkownik
  powiedział „nie” (na razie).
- **2026-12-14 (cd. 4):** encja styku T15 (`p158_contact`) nazywa się „Czujnik przepływu S15” / „Flow switch
  S15” (decyzja użytkownika). Z README i z niewydanej części CHANGELOG usunięte odwołania do Node-RED
  (zasada w claude-memory/README.md); na prośbę użytkownika usunięte też z wydanych sekcji (1.0.0b1, 1.0.0b3). 519 testów.
- **Wydane 1.0.0b4 (2026-12-14):** commity 6b19cf8 (atrybuty, port w opcjach, T15, −50/130 °C, README)
  i 510cdae „Release v1.0.0b4”, tag v1.0.0b4, push. Wydanie na GitHubie (pre-release) tworzy użytkownik.
  Na RPi i głównym HA opcję T15 trzeba raz włączyć ręcznie (stare wpisy mają zapisane False).
- **2026-12-14 (cd. 5), nazwy pól:** po b4 użytkownik widział w opcjach surowe „port”/„source_host” (stare
  tłumaczenia w pamięci przeglądarki; w tagu b4 są) i nie wiedział, co wpisać w filtr IP. Nowe nazwy, te
  same w kreatorze i opcjach: „Port UDP do odbioru danych” (Destination Port), „Adres IP nadawcy danych”
  (zwykle konwerter; gdy dane przekazuje inne urządzenie, jego adres; puste = każdy), „Adres IP konwertera
  do zapytań” (Device IP), „Port konwertera do zapytań” (Device Port). README: kroki z nazwami pól + tabela
  „Pole → co wpisać” (PL i EN). Na RPi nadawcą danych jest główny HA (przekazywanie), nie konwerter.
  Niezacommitowane.
- **2026-12-14 (cd. 6):** interwał odpytywania co najmniej 20 s (`MIN_POLL_INTERVAL`, tylko w formularzu;
  stare wpisy < 20 s zostają do zapisania opcji), krótki opis „Najdłuższy czas między dwoma pełnymi
  odczytami, co najmniej 20 s”. Nowy atrybut `raw_value` (wartość wprost z rejestru); atrybuty liczone
  z surowej wartości (`register_attributes(register, raw)`, encje podają tylko adres). README, CHANGELOG.
  520 testów. Niezacommitowane.
- **Wydane 1.0.0b5 (2026-12-14):** commity c433568 (nazwy pól, `raw_value`, interwał ≥ 20 s) i d3ff4e3
  „Release v1.0.0b5”, tag v1.0.0b5, push. Wydanie na GitHubie tworzy użytkownik. Lokalnie (niezacommitowane):
  usunięta pusta linia między punktami „Changed” w sekcji 1.0.0b5 CHANGELOG (release.py scalił dwa nagłówki
  „### Changed” z Unreleased; na przyszłość dopisywać do istniejącego nagłówka).
- **2026-12-15:** „Ostatnie dane” co do sekundy (prośba użytkownika; czas liczony raz na przyjście danych,
  stan zmienia się co ~3 s przy ekontrol → więcej wpisów w historii HA). README (PL i EN): „Testowana na
  pompie PCCO SPLIT 13 kW z oprogramowaniem sterownika w wersji 2u”. Opis „Monitoring pompy ciepła Hewalex
  PCCO SPLIT 13KW” to opis repozytorium na GitHubie (About), nie w plikach; użytkownik zmienia go sam na
  „Monitoring pompy ciepła Hewalex” (brak `gh` na VM). 521 testów. Niezacommitowane.
- **Wydane 1.0.0b6 (2026-12-15):** commity 35b85f5 („Ostatnie dane” z sekundami, sprzęt w README) i 5a80526
  „Release v1.0.0b6”, tag v1.0.0b6, push. Wydanie na GitHubie tworzy użytkownik.
- **2026-12-15 (cd.):** kreator: pola „Adres IP konwertera do zapytań” i „Port konwertera do zapytań” są
  w pierwszym formularzu pod trybem (HA nie pokazuje pól zależnie od wyboru; drugi krok „converter”
  użytkownik przeoczył i uznał, że tych pól nie ma). Krok „converter” usunięty; błędy (w tym `no_answer`)
  wracają do kroku `user`; w trybie „tylko nasłuch” pola konwertera ignorowane. README krok 3, CHANGELOG.
  521 testów. Niezacommitowane.
- **2026-12-15 (cd. 2):** README: usunięte „(a multiple of 32)” / „(wielokrotność 32)” przy Instruction Time out. Niezacommitowane.
- **Wydane 1.0.0b7 (2026-12-15):** commity 69eb6d9 (pola konwertera w pierwszym formularzu, README) i 109e658
  „Release v1.0.0b7”, tag v1.0.0b7, push. Wydanie na GitHubie tworzy użytkownik.
- Wydanie v1.0.0b7 na GitHubie utworzone przez użytkownika. Koniec dnia 2026-12-15.

### 2026-12-21
- Prośba użytkownika: domyślnie włączone encje „Wymagana temperatura pokojowa CO1, komfort” (1176)
  i „…, ekonomiczny” (1178); wersje dla chłodzenia (1180, 1182) bez zmian. Migracja wpisu 1.2 → 1.3
  (`MINOR_VERSION = 3`, wspólna funkcja `_enable_sensor` w `__init__.py`): włącza je też w istniejących
  instalacjach, jeśli wyłączyła je integracja (wyłączone przez użytkownika zostają wyłączone). README (lista
  domyślnie włączonych, PL i EN), CHANGELOG (Unreleased), test migracji. 522 testy, ruff czysty.
  Niezacommitowane.
- **Wydane 1.0.0b8 (2026-12-21):** commity d4f59fd i c193b49 „Release v1.0.0b8”, tag v1.0.0b8,
  push. Wydanie na GitHubie tworzy użytkownik.
- Użytkownik na RPi usunął urządzenie, zaktualizował do b8 i dodał je ponownie: 1176/1178 nie włączyły
  się. Przyczyna (kod HA 2026.10, `entity_registry.async_get_or_create`): HA trzyma usunięte encje
  w `deleted_entities` przez 30 dni (`ORPHANED_ENTITY_KEEP_SECONDS`) i przy ponownym utworzeniu encji
  o tym samym unique_id przywraca m.in. `disabled_by`, także INTEGRATION; nowy wpis ma od razu
  minor_version 3, więc migracja się nie wykonuje. Poprawka: `_update_registry` w `__init__.py` po
  utworzeniu platform (oprócz usuwania nieaktualnych encji) włącza encje domyślnie włączone, które
  w rejestrze są wyłączone przez integrację (USER zostaje); lista z `coordinator.add_entities`
  (`enabled_by_default`). HA (`EntityRegistryDisabledHandler`) przeładowuje wpis po 30 s i dodaje encje.
  Test `test_readded_device_enables_default_entities`. CHANGELOG (Unreleased, Fixed). 523 testy, ruff
  czysty. Niezacommitowane.
- **Wydane 1.0.0b9 (2026-12-21):** commity b209022 i 59b74aa „Release v1.0.0b9”, tag v1.0.0b9,
  push. Wydanie na GitHubie tworzy użytkownik.
- Użytkownik (zrzut z opcji): przy dodawaniu urządzenia brak pól „Interwał odpytywania”, „Adres fizyczny
  integracji”, „Adres logiczny integracji” (były tylko w opcjach, kreator brał wartości domyślne).
  Poprawka: wspólne `POLLING_FIELDS` w `config_flow.py` (USER_SCHEMA i OPTIONS_SCHEMA); w kreatorze
  te same sprawdzenia co w opcjach: `address_taken` (1 i 4), w trybie bez ekontrol `interval_too_long`
  względem domyślnych 5 minut (tekst błędu z „300 s” w config.error); zapytanie o numer seryjny w trybie
  bez ekontrol z wybranego adresu. `self._converter` → `self._polling`. Tłumaczenia: pola w config.step.user
  z przedrostkiem „Tylko w trybach z odpytywaniem:”, opis kroku. Nowy test: każde pole obu formularzy
  ma nazwę i opis w en i pl. README krok 3 (PL i EN), CHANGELOG. 526 testów, ruff czysty. Niezacommitowane.
- **Wydane 1.0.0b10 (2026-12-21):** commity 4961856 i cf66321 „Release v1.0.0b10”, tag v1.0.0b10,
  push. Wydanie na GitHubie tworzy użytkownik.
- Na stronie wydań b10 jest pod b9 i b8. Przyczyna (API GitHuba): daty dobre (b8 17:47, b9 18:00, b10
  18:11 UTC), ale wydania z tego samego dnia GitHub sortuje po nazwie tagu jak tekst; API zwraca b9, b8,
  b10, b7. HACS (kod `hacs/integration` `repositories/base.py`) bierze pierwsze przedwydanie z API jako
  dostępne → oferuje b9; przy zainstalowanej b9 nie pokaże b10 jako aktualizacji (AwesomeVersion: b10 > b9,
  więc z b10 nie proponuje cofnięcia). Rekomendacja dla użytkownika: usunąć na GitHubie wydania (nie tagi)
  v1.0.0b8 i v1.0.0b9 i dopisać ich opisy do wydania v1.0.0b10; doraźnie wybrać v1.0.0b10 ręcznie w HACS.
  Zasada na przyszłość dopisana w README.md pamięci.
- Użytkownik usunął wydania v1.0.0b8 i v1.0.0b9 (tagi zostały) i zmienił opis b10. Decyzja: stabilna
  **1.0.0** (ten sam kod co b10). Skrypt wydań: zdanie wstępne bety („First beta of version 1.0.”) nie
  trafia już jako podsekcja do wersji stabilnej (`_split`, test). README: „Status: version 1.0.” /
  „Wersja 1.0.”. Po wydaniu użytkownik ma usunąć wydanie v1.0.0b10 (ten sam dzień: „v1.0.0b10” jako tekst
  przed „v1.0.0”, HACS z betami pokazywałby b10).
- **Wydane 1.0.0 (2026-12-21):** commity 05e70fe i 1bca009 „Release v1.0.0”, tag v1.0.0, push. Sekcja
  [1.0.0] w CHANGELOG zbiera bety b1–b10. Wydanie na GitHubie tworzy użytkownik.
- Wydanie v1.0.0 na GitHubie utworzone przez użytkownika (stabilne, latest); wydanie v1.0.0b10 usunięte.
- README (prośba użytkownika): nowa sekcja „Podłączenie przewodów” / „Wiring” z tekstem użytkownika
  (WAŻNE: wyłącz zasilanie sterownika; złącze RS485-2, zaciski 3, 4, to samo co do ekontrol, konwerter
  wpięty równolegle pod te same zaciski; połączenie konwerter (bramka) – panel – ekontrol). Wymagania:
  „równolegle z modułem ekontrol” zamiast „w szeregu”. Schemat (EN): Home Assistant – UDP – konwerter –
  RS485 – G-426 (RS485-2, zaciski 3, 4) – te same zaciski – ekontrol. Użytkownik pisze „moduł PG-426”
  (tak też portal ekontrol: „Stan kontrolera PG-426”), reszta README „G-426”: zostawione jak napisał,
  zapytany o ujednolicenie (bez odpowiedzi: zostaje PG-426 w sekcji, G-426 w reszcie). Urwane zdanie
  „Projekt testowany” usunięte na prośbę użytkownika. Commit i push bez nowej wersji.
- README: nazwa sterownika ujednolicona na „G-426” w całym README (decyzja użytkownika; w sekcji
  o przewodach było „PG-426”).
