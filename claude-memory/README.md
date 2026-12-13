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
- `captures/` (gitignore): nagrania ruchu z `tools/capture.py` (surowe `*.jsonl`, `*-ref.jsonl` z Node-RED,
  `*-stats.txt`). Podgląd: `.venv\Scripts\python tools\analyze.py`.
- Narzędzia w `tools/` (na bibliotece `geco`; poza symulatorem tylko słuchają): `capture.py` (nagrywanie),
  `analyze.py` (podsumowanie nagrania), `listen.py` (podgląd zmian rejestrów na żywo), `replay.py`
  (odtwarzanie nagrania na UDP, domyślnie tylko localhost), `make_fixture.py` (zanonimizowane fixtures).

## Zasady pracy (ustalone z użytkownikiem 2026-12-09)

- Pamięć trzymamy tylko tutaj (w repozytorium), a nie w globalnej pamięci Claude.
- Praca etapami; po każdym kroku aktualizuj `postep.md` (data, co zrobione, co dalej).
- Przed uruchomieniem podagenta lub długiej pracy pytaj o zgodę, bo możemy przerwać i wrócić innego dnia.
- Zakres na teraz: tylko odczyt **przez nasłuch**: nie wysyłamy żadnych ramek na RS485 (master to ekontrol).
  Zapis parametrów jest później (etap 6).
- Konwencje kodu: kod (nazwy, identyfikatory) po angielsku; komentarze po polsku i po angielsku.
- Repozytorium: https://github.com/ratajczykmarcin/ha-hewalex (publiczne): nie wrzucać numeru seryjnego
  pompy, adresów MAC ani zrzutów ekranu z prywatnymi danymi.
- Produkcyjny HA (HA OS, Node-RED jako dodatek): nic nie wgrywamy aż do etapu 5. Testy lokalnie.
- Python dla HA: 3.14.
