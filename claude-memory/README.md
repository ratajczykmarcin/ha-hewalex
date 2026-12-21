# Pamięć projektu HewalexHA — indeks

Ten katalog to pamięć Claude dla tego projektu. Czytaj na starcie sesji.

## Pliki

- [postep.md](postep.md): **gdzie skończyliśmy**, następny krok, dziennik sesji. Czytaj zawsze jako pierwszy.
- [plan.md](plan.md): plan działania (etapy 0–6), architektura, decyzje do podjęcia lub już podjęte.
- [analiza-istniejacego-systemu.md](analiza-istniejacego-systemu.md): jak działa obecny system (Node-RED + MQTT + YAML w HA) i wykryte niespójności.
- [protokol-geco.md](protokol-geco.md): specyfikacja protokołu RS485 Hewalex (GECO / G-426) odtworzona z kodu Node-RED.
- `dane/parametry-z-node-red.txt`: wszystkie 358 parametrów z węzła „Definicja listy parametrów” (adres, liczba bajtów, r lub r/w, mnożnik, jednostka, min/max, nazwa, enumy i opisy bitów).
- `dane/dekodery-blokow.txt`: dla każdego bloku odczytu: offset w ramce, rejestr, typ (int16le/uint32le/int8…) i skala z węzłów buffer-parser.

## Źródła w repozytorium

- `HA Istniejące/flows PC_odczytZapis v3.json`: flow Node-RED (286 węzłów, ok. 730 KB).
- `HA Istniejące/include/...`: YAML HA (sensory MQTT, binary_sensor, input_*, automatyzacje).
- `HA Istniejące/Karty/`: karty Lovelace.
- `HA Istniejące/Konwerter/`: typ konwertera i zrzuty ekranu jego konfiguracji.
- `HA Istniejące/Analiza ramek/Ramki MRA.xlsx`: stara ręczna analiza ramek użytkownika (wnioski w
  analiza-istniejacego-systemu.md). Czytać przez `.venv` z openpyxl.
- `HA Istniejące/Analiza ramek/ParametryEkontrol2026.txt`: **aktualna (2026) lista parametrów z portalu
  ekontrol** (JSON z BOM). Nowsza niż lista w Node-RED; różnice w analiza-istniejacego-systemu.md.
- `HA Istniejące/` jest w `.gitignore` (prywatne dane): tylko lokalnie, nie ma go w repozytorium.
- `captures/` (gitignore, zawierają numer seryjny): nagrania ruchu z `tools/capture.py` (surowe `*.jsonl`,
  `*-ref.jsonl` z Node-RED, `*-stats.txt`), pomiary odpytywania `poll-20261213-live*.jsonl`, nagranie z RPi
  `rpi-20261213-poll.jsonl`. Podgląd: `.venv\Scripts\python tools\analyze.py`.
- Narzędzia w `tools/` (na bibliotece `geco`): tylko słuchają `capture.py` (nagrywanie), `analyze.py`
  (podsumowanie nagrania), `analyze_polling.py` (odczyty mastera względem rytmu ekontrol, powtórzenia),
  `replay.py` (odtwarzanie nagrania na UDP, domyślnie tylko localhost), `listen.py` (podgląd na żywo i stan
  magistrali), `make_fixture.py` (zanonimizowane fixtures). **Nadają** tylko z `--i-know-this-transmits`:
  `listen.py --poll IP:port` (odpytywanie jak integracja) i `probe.py` (jedno zapytanie). `simulator.py`:
  symulowany konwerter ze sterownikiem (opcjonalnie ruch ekontrol), do prób bez magistrali. Wydania:
  `release.py`; tłumaczenia encji: `gen_translations.py`; ikona: `make_icon.py`.

## Zasady pracy (ustalone z użytkownikiem 2026-12-09)

- Pamięć trzymamy tylko tutaj (w repozytorium), a nie w globalnej pamięci Claude.
- Praca etapami; po każdym kroku aktualizuj `postep.md` (data, co zrobione, co dalej).
- Przed uruchomieniem podagenta lub długiej pracy pytaj o zgodę, bo możemy przerwać i wrócić innego dnia.
- Zakres: tylko odczyt. **Domyślnie tylko nasłuch**; ramki wysyłamy wyłącznie w trybie włączonym przez
  użytkownika w ustawieniach (decyzja 2026-12-13, CLAUDE.md), przy ekontrol tylko w oknach ciszy. Testy
  nadawania na prawdziwej magistrali tylko za zgodą użytkownika i pod jego nadzorem (Node-RED: wysyłanie
  wyłączone na czas pomiaru). Zapis parametrów jest później (etap 6).
- Konwencje kodu: kod (nazwy, identyfikatory) po angielsku; komentarze po polsku i po angielsku.
- Teksty dla użytkownika (README, CHANGELOG, tłumaczenia, opisy w formularzach): **bez odwołań do Node-RED**
  i „dawnej konfiguracji” (użytkownik 2026-12-14: „kto ma wiedzieć, co było w Node-RED”). Polska część
  README jest wzorcem użytkownika; angielską tylko do niej dopasowywać, bez rozbudowy.
- Repozytorium: https://github.com/ratajczykmarcin/ha-hewalex (publiczne): nie wrzucać numeru seryjnego
  pompy, adresów MAC ani zrzutów ekranu z prywatnymi danymi.
- Produkcyjny HA (HA OS, Node-RED jako dodatek): od 1.0.0b1 integracja działa tam równolegle w trybie
  nasłuchu (port 4198). Testy najpierw lokalnie i na RPi (192.168.2.204).
- Commity, push, tagi tylko za wyraźną zgodą użytkownika; wydania na GitHubie tworzy użytkownik ręcznie.
- **Kolejność wydań na GitHubie** (sprawdzone 2026-12-21 przez API): wydania z tego samego dnia GitHub
  układa według nazwy tagu porównywanej jak tekst („v1.0.0b9” przed „v1.0.0b10”), a HACS/Marketplace
  bierze **pierwsze** przedwydanie z tej listy jako najnowsze (`repositories/base.py`, `data.prerelease`).
  Nie wydawać tego samego dnia wersji, której numer ma więcej cyfr niż poprzednia (b9 → b10, b99 → b100).
  Przed commitem: przejrzeć diff pod kątem numeru seryjnego, MAC, e-maila.
- Python dla HA: 3.14.
