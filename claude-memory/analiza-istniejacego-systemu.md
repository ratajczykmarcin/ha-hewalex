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
