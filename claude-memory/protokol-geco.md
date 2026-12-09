# Protokół RS485 Hewalex (GECO, sterownik G-426): specyfikacja

Odtworzona z flow Node-RED (`flows PC_odczytZapis v3.json`). Pola oznaczone „?” trzeba
potwierdzić na rzeczywistych ramkach.

## Warstwa fizyczna

- RS485, 38400 bps, 8N1, bez kontroli przepływu.
- Konwerter Waveshare RS485 TO ETH (B), fw V1.452, IP 192.168.2.102, port 4196, tryb **UDP**.
  Dest IP 192.168.2.122:4196 (Home Assistant), Dest. Mode: Dynamic.
  Multi-host: włączony, timeout zapytania 224 ms, detekcja konfliktu RS485 (bus idle 20 ms).
  Framing: max interval 3 ms, max frame 1300 B. Konwerter czasem **skleja zapytanie i odpowiedź
  w jeden datagram UDP**, więc parser musi umieć rozdzielić kilka ramek w jednym pakiecie.
- Node-RED: `udp in` na porcie 4196, `udp out` do 192.168.2.102:4196 (port źródłowy 4197).

## Ramka

```
off len pole
0   1   0x69: znacznik początku
1   1   adres fizyczny odbiorcy
2   1   adres fizyczny nadawcy
3   1   0x84 (stała)
4   2   0x00 0x00
6   1   długość payloadu w bajtach (od off 8 do końca ramki, z CRC16)
7   1   CRC8 DVB-S2 (poly 0xD5, init 0x00) z bajtów 0..6
--- payload ---
8   2   adres logiczny odbiorcy (LE: [adr, 0x00])
10  2   adres logiczny nadawcy (LE)
12  1   funkcja: 0x40 = odczyt (zapytanie), 0x50 = odpowiedź na odczyt, 0x60 = zapis,
        0x70 = odpowiedź na zapis (potwierdzone w nagraniu)
13  1   0x80 (stała?)
14  1   0x00 (?)
15  1   liczba bajtów danych (max 60 w odczycie)
16  2   adres początkowy rejestru (uint16 LE)
18  n   dane (w odpowiedzi 0x50 i w zapisie 0x60)
end-2 2 CRC16 XMODEM (poly 0x1021, init 0x0000) z bajtów 8..end-3, zapis big-endian (hi, lo)
```

- Zapytanie odczytu: 20 bajtów (payload 12). Odpowiedź: 20 + n bajtów.
- Weryfikacja odpowiedzi w Node-RED: odFizyczny == 4, odLogiczny == 2, adres początkowy, dokładna
  długość bufora, CRC8 nagłówka i CRC16 payloadu.

## Adresy na magistrali

| urządzenie | fiz. | log. | uwagi |
|---|---|---|---|
| sterownik G-426 (PCCO) | 4 | 2 | odpowiada funkcją 0x50 |
| **modem ekontrol** (połączenie z serwerami Hewalex), master magistrali | 1 | 1 | cyklicznie wysyła 0x40; integracja dekoduje odpowiedzi na jego zapytania |
| Node-RED (obecny flow) | 3 | 3 | wysyła 0x40 i 0x60; integracja NIE będzie tego robić |

Fizycznie: sterownik ↔ konwerter Waveshare (wpięty w magistralę) ↔ modem ekontrol.
Decyzja użytkownika: **tylko nasłuch**, żeby nie zakłócać komunikacji ekontrol ↔ sterownik.

## Rejestry

- Adresowanie **bajtowe**: rejestr = offset bajtu; dane w ramce: `offset = 18 + (rejestr - start)`.
- Wartości little-endian. Najczęściej int16 ze znakiem; temperatury ×0,1 °C.
- −50,0 °C (surowe −500) oznacza brak czujnika lub rozwarcie. Użytkownik ma na T12 (p152)
  termostat, a na T15 (p158) czujnik przepływu S15, więc −50 interpretuje jako off.
- uint32: numer seryjny p106, alarmy p414/p418/p422/p426, programy czasowe
  (24 bity = 24 godziny; Pn-Pt, So, Nd).
- 1 bajt: data i czas 120–127 (rok-2000, miesiąc, dzień, dz. tyg., godz., min, sek), 399–403, 430–449.
- Bitfieldy: p194 (wejścia), p196 (stan algorytmu), p208 (wyjścia MG426), p334/p384 (przekaźniki PC1/PC2),
  p336–340 i p386–390 (zabezpieczenia i błędy PC1/PC2), p414–426 (alarmy).
- Pełna lista: `dane/parametry-z-node-red.txt`. Typy i skale z dekoderów: `dane/dekodery-blokow.txt`.

## Bloki odczytu (aktualne, „v2”)

| flaga | start | bajtów | dł. odpowiedzi | zawartość |
|---|---|---|---|---|
| F1 | 100 | 60 | 80 | ID, wersje, s/n, zegar, stan, T1–T15 |
| F2 | 160 | 56 | 76 | T16, statusy czujników, wejścia, stan algorytmu, biegi, wyjścia |
| F3 | 300 | 60 | 80 | jedn. zewn. PC1: Ta, Tp, Td, Ts, EEV, prąd, napięcie, Hz, ciśnienia, defrost, błędy |
| F4 | 360 | 58 | 78 | PC2 + 399–414 (biegi auto, zadane CWU/CO, alarmy 1) |
| F5 | 418 | 60 | 80 | alarmy 2–4, statusy 430–449, 450–477 |
| F6 | 478 | 12 | 32 | wersje oprogramowania, warunek defrostu |
| F7 | 998 | 60 | 80 | status zapisu, konfiguracja 1000–1056 |
| F8 | 1058 | 60 | 80 | 1058–1117 (CWU, cyrkulacja, programy CWU, antylegionella) |
| F9 | 1118 | 60 | 80 | 1118–1177 |
| F10 | 1178 | 60 | 80 | 1178–1237 (CO1) |
| F11 | 1238 | 58 | 78 | 1238–1295 (magazyn ciepła, CO2) |
| F12 | 1296 | 60 | 80 | 1296–1355 |
| F13 | 1356 | 60 | 80 | 1356–1415 |
| F14 | 1416 | 36 | 56 | 1416–1451 |

Stara wersja („v1”, w kodzie nadal są dekodery): F12 = 1296/54 B (74), F13 = 1364/60, F14 = 1424/28 (48).
Komentarz autora: „Hewalex zmienił zapytanie do sterownika i przesunął adresację”. Bloki 216–299
i 490–997 to rezerwa (nieodczytywane).

## Obserwacje z nagrań (2026-12-09, pierwsze ok. 3,5 min; pełna analiza po 45 min)

- **ekontrol (1/1) odpytuje DOKŁADNIE te same 14 bloków co Node-RED** (100, 160, 300, 360, 418, 478,
  998, 1058, 1118, 1178, 1238, 1296, 1356, 1416) **co ok. 56,3 s**, seriami (zapytania co ok. 0,3 s,
  odpowiedź po ok. 25 ms). Lista bloków w Node-RED jest więc kopią zapytań ekontrol. **Sam nasłuch
  daje komplet danych co ok. 56 s.**
- ekontrol czyta też rejestr **76 (2 B) co ok. 1,9 s** (0,3–3,3 s). Rejestru nie ma na liście parametrów.
- ekontrol co ok. 61 s **zapisuje (0x60) rejestry 50–75 (26 B)**; sterownik potwierdza funkcją
  **0x70 = odpowiedź na zapis** (start 50, count 26). Zawartość nieznana (zegar? status online?).
- Node-RED (3/3): jego zapytań NIE widać w UDP (konwerter nie odsyła tego, co sam nadaje),
  widać odpowiedzi sterownika do 3/3: każdy blok co ok. 15–23 s. Node-RED zapisywał też 1246, 1250
  i 1254 (programy magazynu ciepła): 0x70 do 3/3.
- Odpowiedzi do 3/3 też są dekodowalne: dopóki działa Node-RED, nasłuch dostaje dane co ok. 15–20 s.
- Brak sklejonych datagramów, śmieci i błędów CRC w tej próbce. JSON wzorcowy przychodzi co ok. 15–20 s.

## Zapis (0x60): poza zakresem na teraz

Payload: `[dl,0,sl,0,0x60,0x80,0x00,2,adrLo,adrHi,valLo,valHi]` + CRC16. Odpowiedź na zapis: nieznana
(do sprawdzenia). Status zapisu w p998 (0 = data i czas w toku, 1 = błąd daty, 2 = parametry w toku, 3 = błąd parametrów?).

## Taktowanie (jak robi to Node-RED)

- Na magistrali jest drugi master (fiz. 1), więc wysyłamy tylko po ≥500 ms ciszy od ostatniej ramki.
- Cykl: po kolei F1..F14 (zawsze pierwsza nieodczytana flaga), po skompletowaniu publikacja
  i reset flag. Watchdog 5 min bez pełnego cyklu → „offline” i reset kolejki.

## Prior art (sprawdzone 2026-12-09)

- github.com/Chibald/Hewalex2Mqtt: bramka MQTT dla PCWU/ZPS (nie PCCO).
- hewalex-geco-protocol (mvdklip, forki ristoksi i aelias-eu): Python, G-422/G-426, PCWU/ZPS.
  Przed ewentualnym użyciem trzeba sprawdzić licencję.
- Domoticz-Hewalex (mvdklip).
- Brak gotowej integracji HACS dla PCCO.
