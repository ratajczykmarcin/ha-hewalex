# Plan: integracja HACS `hewalex` dla PCCO (odczyt, tylko nasłuch)

Status: plan zaktualizowany 2026-12-09 (sesja 2) po decyzjach użytkownika.

## KLUCZOWE OGRANICZENIE: tylko nasłuch, NIE wysyłamy ramek

Konwerter Waveshare jest wpięty w magistralę RS485 między sterownik pompy (G-426) a modem
**ekontrol**, który łączy się z serwerami Hewalex. Mastera na magistrali pełni ekontrol (adres fiz. 1,
log. 1): to on odpytuje sterownik. Własne ramki mogłyby zakłócić komunikację ekontrol ↔ sterownik,
więc integracja **wyłącznie słucha** i dekoduje odpowiedzi sterownika (0x50) na zapytania ekontrol.
Trybu aktywnego (wysyłania) nie robimy. Zapis parametrów (etap 6) wymaga osobnej analizy.

Konsekwencje:
- Dostajemy tylko te rejestry, o które pyta ekontrol, i tak często, jak on pyta. Ustali to nagranie ruchu (0.3).
- Dekodowanie ogólne po (adres początkowy, liczba bajtów) z odpowiedzi, a nie po sztywnej liście bloków.
  Odporne na zmiany zapytań ekontrol (Hewalex już raz je zmienił: v1 na v2).
- Integracja jest typu push (`iot_class: local_push`): listener UDP → parser → koordynator.
- Uwaga: obecny flow Node-RED MA węzły wysyłające (zapytania F1–F14 jako fiz. 3 i zapisy 0x60).
  W nagraniach odróżniamy ruch Node-RED (fiz. 3) od ruchu ekontrol (fiz. 1).

## Decyzje (podjęte 2026-12-09)

- D1 Domena `hewalex`, profil urządzenia PCCO (z myślą o innych urządzeniach Hewalex później).
- D2 Repozytorium: https://github.com/ratajczykmarcin/ha-hewalex (publiczne). Na końcu README z instrukcją
  i licencją MIT.
- D3 Praca w VS Code. Python z HA wymaga 3.14 (domyślny od HA 2026.3); na komputerze jest tylko 3.9 (VS).
  Rozszerzenia VS Code i Pythona przygotujemy na początku.
- D4 Node-RED (dodatek w HA) powieli surowe ramki z `udp in` na komputer dev, UDP port 4196.
- D5 HA OS, Node-RED jako dodatek. **Do produkcyjnego HA nic nie wgrywamy** aż do etapu 5.
- D6 Kod po angielsku, **komentarze po polsku i angielsku**.
- D7 (z rekomendacji) Encje: parytet z obecnymi ~60, reszta znanych parametrów wyłączona domyślnie.
- (2026-12-09, sesja 3) **Aktualizacja encji natychmiast po odebraniu odpowiedzi** (bez throttlingu).
  Gdy Node-RED nie odpytuje, ekontrol pyta co ok. 1 min. Użytkownik chciałby niektóre dane co ok. 20 s
  (automatyka domu). Przy samym nasłuchu częstotliwość wyznacza ekontrol; 20 s wymagałoby własnych
  zapytań (tryb aktywny dla wybranych bloków, tak jak robi to dziś Node-RED). To decyzja na później,
  po analizie nagrań. Timeout niedostępności: domyślnie 5 min.
- (sesja 3) Testy bez Dockera i bez drugiej instalacji HA. Jeśli HA będzie naprawdę potrzebny, to
  testowy HA na zewnętrznym RPi. WSL2 i Docker Desktop użytkownik dopuszcza, ale **komputer dev to
  maszyna wirtualna VirtualBox**, więc wymagałyby zagnieżdżonej wirtualizacji (ryzykowne). Preferuj
  RPi albo testy bez HA (pytest na czystym Pythonie i replay).
- (sesja 3) `HA Istniejące/` w `.gitignore`; `claude-memory/` **ma być w repozytorium**.
- (2026-12-10, sesja 4) **Testy HA lokalnie na Windows** (`pytest-homeassistant-custom-component` w `.venv`
  z obejściami: zaślepki `fcntl` i `resource`, wyłączona blokada gniazd). **GitHub Actions pomijamy** (na razie).
  Dev Container / WSL2 odrzucony (VM VirtualBox bez zagnieżdżonej wirtualizacji). Po etapie 3 od razu
  **testy na RPi z HA OS**. Przed testami na RPi: **README na GitHubie z instrukcją instalacji**, żeby na RPi
  sprawdzić też proces instalacji przez HACS i dodawania integracji do HA (przyciski My Home Assistant).
- (2026-12-10, sesja 4) **Wersjonowanie:** SemVer, `CHANGELOG.md` (Keep a Changelog), wersja w `manifest.json`
  = tag `vX.Y.Z`, `tools/release.py` (podbija wersję, przenosi „Unreleased”, drukuje opis wydania).
  **Wydania (GitHub Releases) tworzy użytkownik ręcznie na GitHubie** (Claude przygotowuje commit, tag
  i tekst opisu). Aktualizacje wykrywa HACS (encja update w HA). v0.1.0 = szkielet + ikona; v0.2.0 = etap 4.
- (2026-12-10, sesja 4) **Encje etapu 4: WSZYSTKIE rejestry z nazwami PL i EN** (także stany enumów i bity),
  parytet z obecnym systemem włączony domyślnie, reszta wyłączona (D7). Ikona: własna neutralna (nie logo
  Hewalex), `custom_components/hewalex/brand/`.

## Jak testujemy (standard u twórców integracji HA)

1. **Testy jednostkowe protokołu** (pytest, Python 3.14 na Windows w venv): na nagranych ramkach, bez HA.
2. **Narzędzia dev:** `tools/capture.py` (nagrywanie ruchu UDP), później `tools/replay.py` (odtwarzanie
   nagrania na UDP z oryginalnym taktowaniem), więc da się testować bez pompy.
3. **Lokalna, jednorazowa instancja HA na komputerze dev** w VS Code Dev Container (Docker; tak pracują
   deweloperzy HA i szablon integration_blueprint). F5 uruchamia HA na localhost:8123 z naszą integracją,
   zasilaną ruchem z Node-RED albo z replay. Wymaga WSL2 i Docker Desktop (od etapu 3; teraz ich nie ma).
4. **Testy integracji** z `pytest-homeassistant-custom-component` (config flow, encje), w kontenerze.
5. **Produkcja:** dopiero stabilna wersja (najpierw pre-release), przez HACS jako custom repository.

## Struktura repozytorium (docelowo)

```
custom_components/hewalex/
  __init__.py  manifest.json  config_flow.py  const.py  coordinator.py  entity.py
  sensor.py  binary_sensor.py  diagnostics.py  strings.json  icons.json  translations/{en,pl}.json
  geco/  crc.py  frame.py (parser strumienia)  listener.py (UDP)  registers.py  pcco.py
tests/   fixtures/ (nagrania, numer seryjny zanonimizowany)  test_*.py
tools/   capture.py  replay.py
.devcontainer/  .vscode/  hacs.json  README.md  LICENSE  pyproject.toml  .github/workflows/
```

## Etapy

**Etap 0: przygotowanie**
- 0.1 Decyzje: zrobione (poza drobnymi pytaniami w postep.md).
- 0.2 Środowisko: Python 3.14 i venv, rekomendowane rozszerzenia VS Code (`.vscode/extensions.json`),
  `.gitignore`, `pyproject.toml` (ruff, pytest).
- 0.3 Nagranie ruchu: `tools/capture.py` (tylko biblioteka standardowa, działa też na Pythonie 3.9)
  i Node-RED powielający ramki. Nagrać ≥ kilka pełnych cykli ekontrol **oraz równocześnie JSON
  z MQTT `host/hewalex`** (wartości referencyjne). Ustalić: jakie bloki odpytuje ekontrol, jak często,
  czy pojawia się blok 100 (numer seryjny p106 na unique_id).
- Punkt kontrolny: nagrania i JSON referencyjny w `captures/` (poza gitem), statystyka bloków w pamięci.

**Etap 1: biblioteka `geco` (bez HA)**
- CRC8 i CRC16, parser strumienia (wiele ramek w datagramie, resync na 0x69, walidacja), mapa rejestrów
  PCCO (czyste nazwy, typy, skale), dekodowanie dowolnego zakresu (start, n). Testy zgodności
  z JSON z Node-RED; rozstrzygnąć rozbieżności skal.
- Fixtures do repo z zanonimizowanym numerem seryjnym (repo publiczne), z przeliczonym CRC.

**Etap 2: listener** (ZROBIONY 2026-12-10)
- asyncio UDP (bind port, opcjonalny filtr IP źródła), statystyki, `tools/replay.py`, testy.

**Etap 3: szkielet integracji** (wymaga Dev Container: WSL2 i Docker Desktop)
- manifest (local_push), hacs.json, config flow (port, filtr IP, czekanie na pierwszą poprawną ramkę,
  unique_id z p106 jeśli dostępny), options (throttle, timeout, T12 i T15), koordynator push, urządzenie,
  diagnostics, tłumaczenia PL i EN, testy config flow.

**Etap 4: encje odczytu**
- sensory, enumy, stan algorytmu, alarmy, binary_sensory z bitów, łączność i czas ostatnich danych,
  zegar sterownika. Parytet z MQTT (tabela stara encja → nowa encja). Porównanie z Node-RED na żywo.
- Programy godzinowe (np. magazyn ciepła 1246, 1250, 1254): binary_sensor „program aktywny teraz” (dzień
  tygodnia i godzina z zegara sterownika p120–p126 albo HA) i atrybuty z listą godzin dla każdego dnia.
  Użytkownik steruje magazynem ciepła, zapisując cały dzień jako on albo off.

**Etap 4: projekt encji (zaproponowany 2026-12-10, do potwierdzenia przez użytkownika na starcie sesji 5)**
- Skala: 354 rejestry (249 NUMBER, 61 ENUM, 13 BITS ze 140 bitami, 31 SCHEDULE), 203 zapisywalne.
- NUMBER → sensor; device_class z jednostki (°C, A, V, Hz, bar, min, s, rpm; % bez klasy). Nastawy
  (zapisywalne) na razie też jako sensory tylko do odczytu (zapis = etap 6).
- ENUM → sensor `device_class: enum` z przetłumaczonymi stanami (klucze stanów stałe, po angielsku).
- BITS → binary_sensor na każdy bit (alarmy: `device_class: problem`), większość domyślnie wyłączona.
- SCHEDULE → binary_sensor „program aktywny teraz” (dzień tygodnia i godzina z zegara sterownika
  p120–p126), atrybuty: lista godzin dla każdego dnia.
- Zegar sterownika p120–p127 → jeden sensor timestamp zamiast 8 rejestrów.
- T12 (p152) i T15 (p158): binary_sensor jak w obecnym systemie (−50 = wyłączony; u użytkownika termostat
  i czujnik przepływu S15); w nagraniach przy „włączonym” wartość 130,0.
- Domyślnie włączone: parytet z obecnym systemem (lista w analiza-istniejacego-systemu.md: ok. 50 sensorów
  i 13 binary_sensorów); reszta utworzona, ale wyłączona (D7).
- Nazwy i stany: wszystkie PL i EN z jednej tabeli źródłowej; skrypt generuje `translations/en.json` i `pl.json`;
  test: każdy translation_key i stan ma tekst w obu językach. unique_id bez zmian: `{serial}_p{adres}`
  (bity: `{serial}_p{adres}_b{bit}`).
- Kroki: 4.1 model encji (klasyfikacja rejestrów, klucze), 4.2 tabela tłumaczeń + generator, 4.3 platformy
  (sensor, enum, binary_sensor z bitów, harmonogramy, zegar), 4.4 testy, 4.5 RPi i wydanie v0.2.0.

**Wersja 1.x: tryby z nadawaniem (decyzja użytkownika 2026-12-13)**
- Tryb domyślny bez zmian: sam nasłuch. Nadawanie tylko w trybie włączonym w ustawieniach integracji.
- Tryb A „nasłuch + dodatkowe odpytywanie” (ekontrol obecny): integracja co N s (np. 20 s, jak Node-RED)
  pyta o bloki danych, ale tylko w oknach ciszy: zaraz po odpowiedzi sterownika na odczyt rej. 76 przez
  ekontrol (co 3,1 s) i poza pełnym cyklem ekontrol (co 56,6 s, ok. 4,5 s serii). Cel: zastąpić odpytywanie
  z Node-RED bez kolizji (`repeated_requests` = 0).
- Tryb B „bez ekontrol”: do sterownika podłączony tylko konwerter; integracja jedynym masterem, sama czyta
  wszystkie bloki co N s; config flow aktywnie pyta o blok 100 (numer seryjny).
- Kolejność (punkt po punkcie): 1) wspólny mechanizm nadawania w `geco` + symulator sterownika (bez
  magistrali); 2) test konwertera na żywo: dokąd wysyła dane, gdy HA nadaje (Dest. Mode „Dynamic”);
  3) tryb A z pomiarem kolizji na żywo (zapytania Node-RED wyłączone); 4) tryb B; 5) README, beta.
- Adres integracji jako mastera: domyślnie fiz. 5, log. 4 („numer dalej” niż Node-RED 3/3; fiz. 1 i 4
  zajęte). Sterownik: 4/2. Konwerter nie odsyła własnego nadawania, więc naszych zapytań nie widać
  w nasłuchu, tylko odpowiedzi do 5/4.
- Tryb A, harmonogram (2026-12-13, pomysł użytkownika): pełny odczyt w jednym odstępie między odczytami
  rej. 76; interwał liczony od ostatniego pełnego odczytu (naszego lub serii ekontrol), odczyty równo
  między seriami ekontrol. Powtórzenia ekontrol ~2 na nasz odczyt to jego reakcja, nie kolizje.
- Tryb B (2026-12-13): **użytkownik nie może go sprawdzić na prawdziwym urządzeniu** — tylko testy, a w UI
  (wybór trybu, opisy), README i CHANGELOG adnotacja „nie testowane na prawdziwym urządzeniu”. Wybór trybu
  już przy dodawaniu integracji (krok „converter” dla trybów z odpytywaniem); config flow bez ekontrol
  słucha 10 s i nic nie wysyła, jeśli usłyszy ekontrol (błąd ekontrol_present). W pracy oba tryby używają
  `EkontrolSync` (bez ekontrol: cicha magistrala + zwykły interwał; gdy ekontrol się pojawi, jego okna
  i ostrzeżenie w logu). Opcje: w trybie B interwał < czas do niedostępności (błąd interval_too_long).

**Etap 5: jakość i publikacja**
- GitHub Actions (hassfest, HACS action, pytest, ruff), README (PL i EN, konfiguracja Waveshare i
  Node-RED niepotrzebny), licencja MIT, CHANGELOG, pre-release, instalacja z HACS na produkcji, migracja.

**Etap 6 (później): zapis**: osobna analiza, bo ekontrol jest masterem na magistrali.

## Ryzyka

- ekontrol może nie pytać o wszystkie rejestry albo pytać rzadko: część encji będzie rzadko aktualna
  albo w ogóle niedostępna. Ustalimy to w 0.3.
- Firewall Windows musi przepuszczać UDP 4196 na komputerze dev.
- Repo publiczne: nie publikować numeru seryjnego, zrzutów z prywatnymi danymi, adresów MAC.
