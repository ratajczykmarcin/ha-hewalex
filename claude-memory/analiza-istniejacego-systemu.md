# Analiza istniejącego systemu (stan na 2026-12-09)

## Architektura

```
Pompa PCCO (G-426) ──RS485 38400──> Waveshare RS485-ETH (192.168.2.102:4196, UDP)
        ──UDP──> Node-RED w HA (udp in :4196)
        ──MQTT──> Mosquitto (localhost:1883) ──> sensory MQTT w YAML HA
```

## Node-RED: zakładka „PC Odczyt/Zapis v3” (286 węzłów, 20 grup)

Zależność: `node-red-contrib-buffer-parser` 3.2.2.

Przepływ odczytu:
1. **Nasłuchiwanie**: `udp in` :4196 (bufor). Na starcie inicjuje kontekst flow:
   `listaParametrow` (358 parametrów), `komunikacja` (flagi F_1..F_14), `kolejkaOdczytu` (nrF, blokada).
2. **Kontrola ramek**: długość ≥ 20, parser nagłówka, rozklejanie: jeśli funkcja 0x40 od fiz. 1 i log. 1
   oraz długość ≥ 52, ucina pierwsze 20 B. Potem ramka „standardowa” (0x50 od fiz. 4 i log. 2),
   CRC8, i tylko gdy `blokada == false` przekazuje dalej.
3. **Kontrola / Dekodowanie ramki**: dla każdego bloku węzeł „Odpowiedź od rXXX” (adres, długość,
   CRC16), potem ustawienie flagi F_x i buffer-parser, który zapisuje wartości do `listaParametrow[pXXX].value`.
   Skala ≠ 1 daje `toFixed(1)` (string). Wyjątek: p158 == −50 → "off", w przeciwnym razie "on".
   Ramka F1 dodatkowo zapisuje `date_change` (zegar sterownika jako string pl-PL).
4. Gdy wszystkie flagi F_x są true: `blokada = true`, opóźnienia, potem **publikacja całego `listaParametrow`
   jako JSON na `host/hewalex` (retain, QoS 2)**, „online” na `host/hewalex/availability`, status
   (`ok` albo lista brakujących F_x) na `host/hewalex/status/readparameters`, reset flag i kolejki.
5. **Wyznaczenie pozwolenia zapisu**: trigger 500 ms po ostatniej ramce. Najpierw sprawdza oczekujące
   zapisy (p1262, p1246/1250/1254, p1258, p1072, p1070, p1012, p1160, p1372, p1234), a jeśli brak,
   to **kolejkę odczytu**: wysyła zapytanie o pierwszy blok z F_x == false.
   Uwaga: zapytania wysyłane są tylko w reakcji na ruch na magistrali (drugi master go generuje).
6. Watchdog 5 min bez pełnego cyklu → „offline” i reset kolejki. Węzeł „Reset blokady” jest ręczny.

Automat magazynu ciepła (sterowany przez automatyzację użytkownika): MQTT `ha/hewalex/cmd_magciepla`
`on`/`off` → „Kontrola” → zależnie od dnia tygodnia: rejestr dzisiejszego dnia (1246 Pn-Pt, 1250 So,
1254 Nd) = `FF FF FF 00` (on, wszystkie 24 godziny) albo `00 00 00 00` (off); pozostałe dwa = 0.
Harmonogram jest używany jak włącznik, a nie jako program godzinowy.

Zapis (poza zakresem): MQTT `ha/hewalex/pXXXX/set` → „Kontrola” (zakres, zmiana) → `flow.zapis.pXXXX`
→ ramka 0x60 przy najbliższym oknie ciszy. Grupy „Tryb automatyczny” i „Magazyn ciepła” sterują
p1262 (bieg sprężarki dla PV), programem magazynu ciepła p1246–1254 i temperaturą p1258.

## Home Assistant: YAML

- `configuration.yaml` dołącza katalogi: automations, mqtt sensor i binary_sensor, input_number, input_button, input_select.
- **Sensory MQTT (49 + 4 statusy)**: wszystkie z `host/hewalex`, `value_json.pXXX.value`, availability
  z `host/hewalex/availability`, urządzenie „Pompa ciepła PCCO 13kW”.
  Rejestry: p100, p106, p110, date_change, p128 (enum), p130–p156 (T1–T14 bez T5 i T10), p196 (stan
  algorytmu z bitów), p200, p212, p300–p306, p316, p318, p320, p322, p326, p330, p408, p410, p1002 (enum),
  p1012, p1070, p1072, p1162, p1234, p1236, p1258, p1262.
  Statusy: readparameters, settempmagciepla, set_biegPV, setmagciepla.
- **Binary sensory (13)**: p152 == −50 → termostat T12 off; p158 (S15 przepływ); p208 bity 0, 3, 4, 5, 11, 12
  (pompa P1, zawór ZT2 CWU, cyrkulacja, pompa CO1, grzałka CWU, grzałka CO); p332 bit 0 (defrost);
  p432 (PV); p433 (magazyn ciepła); p1160 (obieg CWU); p464 (tryb gościa).
- input_number (temp. CWU eko/komfort, histereza), input_button (zapisz, odśwież, tryb gościa on/off),
  input_select (obieg CWU), automatyzacje publikujące `ha/hewalex/pXXXX/set`.
- Karty: „Szybkie grzanie wody” (tryb gościa) i „Obieg CWU” (używają card_mod).

## Stara analiza użytkownika: `HA Istniejące/Analiza ramek/Ramki MRA.xlsx` (dodana 2026-12-09)

Plik prywatny (gitignore; zawiera numer seryjny i IP). Arkusze:
- **Analiza**: zapytania ekontrol i odpowiedzi rozpisane bajt po bajcie (adres, „P parametr z ekontrol”,
  nazwa, wartość 1 i 2 bajty, „swap byte” czyli LE, „Wartość w ekontrol” tylko dla p100–p116).
  Kolejność zapytań taka sama jak w nagraniu. Sekcje „Adres nowy” i „offset nowy” pokazują, że po zmianie
  zapytań v1 → v2 **rejestry zachowały adresy bezwzględne**; zmienił się tylko start zapytania
  (np. rejestr 1364 jest pod offsetem 26 zapytania od 1356). Sekcja „Stare zapytania” to v1.
- **Arkusz1**: ustawienie na panelu: adres fizyczny 4, logiczny 2.
- **zapis**: przykłady ramek zapisu 0x60 wysłanych przez ekontrol (fiz. 1) i potwierdzeń 0x70 (bez danych):
  CWU eko 43 °C → rej. 1072 = 430; bieg sprężarki PV 4 → rej. 1262 = 4; magazyn ciepła Pn-Pt ON →
  rej. 1246, 1250, 1254 (4 B, maski godzin); temp. magazynu → 1258 (np. 370 = 37,0 °C);
  tryb gości → 1372 = 1. W tym arkuszu dane zaczynają się w kolumnie S (w „Analiza” w T).
- **Ramka JBE**: jedna odpowiedź (blok 100) rozpisana szczegółowo.

Wnioski ze skoroszytu:
- ekontrol zapisuje rej. 50–75 (26 B) i jest to najpewniej **jego stan sieciowy dla panelu**:
  bajty 62–65 = adres IP modułu ekontrol, bajt 60 = 24 (maska /24?), bajt 54 = 1 (flaga połączenia?).
- Rejestr 76 (czytany przez ekontrol co 3,1 s; ok. 2 s przy kolizjach z Node-RED) w próbce = 0. Hipoteza: flaga zdarzeń panelu.
  Sprawdzić w nagraniach, czy się zmienia.
- Dowody na skale (surowe wartości ze skoroszytu i zakres z listy parametrów):
  - p1022 = 50 → ×0,1 (5,0 °C, zakres 1–15): dekoder Node-RED (×1) jest błędny.
  - p1026 = 20 → ×0,1 (2,0; zakres 0–15): dekoder błędny.
  - p1048 = 90 → ×0,1 (9,0; zakres 0–20): dekoder błędny.
  - p468 = 339 → ×0,1 (33,9 °C): dekoder OK, lista (×1) błędna.
  - p1408 = 40 → ×0,1 (4,0; zakres 2–15): dekoder OK, lista błędna.
  - p1286 = 5 → ×1 (nr krzywej 0–12): dekoder (×0,1) błędny.
  - p1028 (= 0), p1060 (brak danych), p466 (= 2), p470 (= 359), p1406 (= 15): nierozstrzygnięte;
    porównać z nagraniem i JSON-em wzorcowym.

## Rozstrzygnięcia z nagrania 2026-12-09 (surowa wartość → wartość w Node-RED → decyzja)

- p1022 50 → 50 → **×0,1** (5,0 °C); p1026 20 → 20 → **×0,1**; p1048 90 → 90 → **×0,1**;
  p1060 30 → 30 → **×0,1** (3,0 °C, histereza 2–15). Node-RED pokazuje te 4 wartości 10× za duże.
- p1286 5 → 0,5 → **×1** (nr krzywej). Node-RED pokazuje 10× za mało.
- **Potwierdzone przez użytkownika (2026-12-09):** histereza CO p1022 = 5,0; p1026 = 2,0; p1048 = 9,0;
  p1060 = 3,0 (wszystkie ×0,1). Krzywa grzewcza ustawiona na 2: to **p1192 (CO1) = 2**; p1286 = 5 to krzywa
  CO2, a obieg CO2 jest wyłączony (p1270 = 0, p1326 = 0).
- Użytkownik: skale w Node-RED wynikają z atrybutu `multiplier` z listy parametrów, która może być błędna,
  bo pochodzi z (błędnego) oprogramowania producenta. **Nie ufać ślepo `multiplier`**: weryfikować na danych.
- p468 333 → 33,3 → ×0,1 (OK); p1408 40 → 4,0 → ×0,1 (OK).
- p466 142 → 14,2 → ×0,1 (prawdopodobnie temperatura żądana dla sprężarki, °C).
- p470 353 → 35,3 → ×0,1; nazwa „Tryb cichy” raczej błędna (wartość wygląda na temperaturę). Do ustalenia.
- p1028 0 (korekta czujnika: przyjąć ×0,1), p1406 15 („Wolny”): pominąć.
- **p1082: potwierdzony błąd Node-RED**: bajty `14 00` → LE = 20 min (poprawne), Node-RED (BE) pokazuje 5120.
- p116: bajty `02 61`; Node-RED (int8) i portal ekontrol pokazują 2, więc zostaje młodszy bajt.
- p208: surowo 128 (bit 7 = zawór mieszający zamykanie), Node-RED 0. Najpewniej różnica czasowa
  (bit często się zmienia); sprawdzić w etapie 1 na wartościach zsynchronizowanych w czasie.

## Aktualna lista parametrów z ekontrol: `HA Istniejące/Analiza ramek/ParametryEkontrol2026.txt`

JSON (z BOM, czytać `utf-8-sig`), ta sama struktura co lista w Node-RED, klucze "100" zamiast "p100".
Porównanie ze starą listą (2026-12-09), naniesione do `geco/registers.py`:
- Nowe: 1350–1360 i zmienione 1362, 1272: **koperta pracy** (punkty A–D: temp. zewnętrzna i T6, ×0,1 °C).
  U użytkownika wszystkie = 0 (nieustawione). 1350 to już nie 12-bajtowa rezerwa.
- Zmienione nazwy: 430 Tryb goście (stan), 432 Współpraca z PV (status pracy), 436 Rozmrażanie - warunek
  (bitowo), 448 Wersja programu, 449 Błąd czujnika T14, 456 SG Ready (status pracy), 470 Tryb cichy (stan),
  488 Rozmrażanie - warunek, 1154, 1160 włączenie grzania CWU, 1166, 1174 program czasowy 15 min (nie/tak),
  literówka „pomy” → „pompy” (300, 350).
- Bity: 196 bit 13 „Wysoka taryfa - zmienna pomocnicza”; 336/386 bit 5 „[P06] Wysokie ciśnienie w układzie
  chłodniczym”; nowe bity 386: 10–12, 388: 10–12.
- Zmienione limity (ważne dla zapisu w etapie 6): max 65 → 75 dla 1070, 1072, 1186, 1188, 1258, 1236,
  1280, 1282, 1324; 1234/1322 max 64 → 74; min 12 → 25 dla 1236/1324; 1312 max 5 → 7.
- 1264: jednostka °C, wartość 180 → **decyzja użytkownika: ×0,1 °C (18,0 °C)**, znaczenie nieznane.
- Decyzje użytkownika: **p1046 = rozmrażanie manualne (1 = aktywne)**, choć w panelu nie da się go
  włączyć; **p200 = bieg sprężarki 0–10** (201–207 analogicznie dla PC2–PC8).
- p470 „Tryb cichy (stan)”: w nagraniu 353/354 (nie wygląda na stan). **Decyzja użytkownika: zostawiamy
  surową wartość** (×1, bez jednostki); możliwe, że to pole bitowe, do rozbicia w przyszłości.

## Niespójności i podejrzane miejsca (do weryfikacji na danych)

- Skala w dekoderze ≠ mnożnik w liście parametrów:
  - lista ×10, dekoder ×1: p1022, p1026, p1028, p1048, p1060
  - lista ×1, dekoder ×0,1: p466, p468, p470, p1286 (nr krzywej, raczej ×1), p1406, p1408
- p1082 dekodowany jako int16 **BE** (pozostałe LE): prawdopodobnie błąd.
- p196 i p208 mają 4 B, a dekodowane są jako int16 (górne 16 bitów w p198 i p210); opisy bitów mieszczą się w 16.
- p116 i p128 mają 2 B, a dekodowane są jako int8.
- Nazwy parametrów zawierają HTML (`<span>`, `&oacute;`, crowdin), bo pochodzą z portalu eko-lan.
  W integracji trzeba je wyczyścić i przetłumaczyć.
- p152 (T12) i p158 (T15) użytkownik interpretuje inaczej niż temperatury (termostat i czujnik przepływu).
  To zależy od instalacji: w integracji opcja albo autodetekcja (p1450 „Pomiar temperatury pokojowej”).
- Węzły dekodujące stare bloki v1 (1296/74 B, 1364, 1424) nadal są podpięte, choć zapytania idą o v2.
