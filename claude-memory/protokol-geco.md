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
- ekontrol czyta też rejestr **76 (2 B) co 3,1 s** (3,1–3,3 s; zmierzone 2026-12-10 bez nadawania Node-RED).
  Średnie 1,9 s z 2026-12-09 to skutek powtórzeń po kolizjach z Node-RED. Rejestru nie ma na liście
  parametrów. W skoroszycie użytkownika ma wartość 0 (hipoteza: flaga zdarzeń panelu).
- ekontrol co ok. 61 s **zapisuje (0x60) rejestry 50–75 (26 B)**; sterownik potwierdza funkcją
  **0x70 = odpowiedź na zapis** (start 50, count 26, bez danych). Zawartość to najpewniej stan sieci
  ekontrol dla panelu: bajty 62–65 = IP modułu, bajt 60 = 24 (maska?), bajt 54 = 1 (online?).
- **Programy godzinowe** (np. magazyn ciepła: 1246 Pn-Pt, 1250 So, 1254 Nd; analogicznie CWU 1084–1104,
  CO1 1198–1218, CO2 1288–1308, HP 1390–1398, CO3 1426–1446): uint32 LE, używane 24 bity, po jednym na
  godzinę. **POTWIERDZONE 2026-12-09: bit 0 = godzina 00–01 (najmłodszy bit pierwszego bajtu), …,
  bit 23 = 23–24.** Test: użytkownik wyłączył w ekontrol godzinę 0 w Pn-Pt, ekontrol zapisał 1246 =
  `FE FF FF 00`, odczyt 0x00FFFFFE o 22:09:02.
  Drugi test: tylko godzina 14 → ekontrol zapisał `00 40 00 00`, odczyt 0x00004000 (22:17:37). Kolejność
  bajtów LE i numeracja od bitu 0 potwierdzone ostatecznie.
  Historia 1246 w nagraniu: 0 → 0x00FFFFFF (21:52:44, automat) → 0 (22:07:24, automat) → 0x00FFFFFE
  (22:09:02, ekontrol) → 0x00004000 (22:17:37, ekontrol).
- Zapisy ekontrol (fiz. 1) widać w nagraniu Z DANYMI (0x60), a zapisy Node-RED tylko jako potwierdzenie 0x70
  (konwerter nie odsyła własnego nadawania). ekontrol zapisuje cały program (wszystkie 3 rejestry dni),
  a gdy nie dostanie 0x70 w ciągu ok. 0,4 s, ponawia zapis.
- Portal ekontrol może nadpisać stan ustawiony przez inny zapis (pokazuje stan sprzed kilkudziesięciu sekund).
- Zmiany ręczne użytkownika w nagraniu 2026-12-09: 1072 (CWU eko) 460 → 420 o 21:44:22; 1258 (temp.
  magazynu) 390 → 400 o 22:00:25. Skala ×0,1 °C potwierdzona.
- Rejestr 76: przez ok. 26 min nagrania zawsze 0. Dodatkowe odczyty bloku 100 przez ekontrol (38 zamiast
  27) nie wynikają z rejestru 76. **Wyjaśnione 2026-12-10: to powtórzenia po kolizjach z Node-RED.**
- **Adresy rejestrów są bezwzględne i stałe.** Zmiana v1 → v2 przesunęła tylko początki zapytań
  (potwierdza skoroszyt użytkownika), więc dekodujemy po adresie bezwzględnym.
- Node-RED (3/3): jego zapytań NIE widać w UDP (konwerter nie odsyła tego, co sam nadaje),
  widać odpowiedzi sterownika do 3/3: każdy blok co ok. 15–23 s. Node-RED zapisywał też 1246, 1250
  i 1254 (programy magazynu ciepła): 0x70 do 3/3.
- Odpowiedzi do 3/3 też są dekodowalne: dopóki działa Node-RED, nasłuch dostaje dane co ok. 15–20 s.
- Brak sklejonych datagramów, śmieci i błędów CRC w tej próbce. JSON wzorcowy przychodzi co ok. 15–20 s.

## Pełne nagranie 2026-12-09 21:34–22:19 (45 min): `captures/capture-20261209-213412*`

- 6100 datagramów, 6094 ramki, 0 błędów CRC16, **0 datagramów z kilkoma ramkami** (sklejanie nie wystąpiło),
  159 komunikatów JSON wzorcowych. ekontrol: 48 cykli co 54,5 s średnio (56,2–57,2 s; krócej po zapisach).
- **Ramka błędu (NAK) na zapis:** `69 01 04 84 00 00 0A 1B | 01 00 02 00 70 C0 00 09 | CRC16`:
  payload tylko 10 B (bez adresu i danych), bajt 13 = **0xC0 (błąd; 0x80 = OK)**, bajt 15 = kod 0x09.
  Wystąpiła 4× przy zapisach ekontrol 1250 i 1254 zaraz po zapisie 1246 (sterownik zajęty?);
  ekontrol ponowił po ok. 0,4 s i dostał 0x70/0x80. **Parser musi przyjmować payload ≥ 10 B.**
- **Nagłówek z bajtem 3 = 0x86** (zamiast 0x84): `69 03 04 86 00 00 02 5D` (CRC8 OK), sterownik → Node-RED (fiz. 3),
  payload 2 B nie dotarł w datagramie. Najpewniej NAK warstwy łącza po kolizji (22:05:10, tuż po
  zniekształconym zapytaniu ekontrol o rejestr 76).
- **Kolizje Node-RED z ekontrol (POTWIERDZONE 2026-12-10, sekcja niżej):** 2 zniekształcone zapytania
  ekontrol (22:05:10, 22:14:42), NAK 0x86 do Node-RED oraz **578 powtórzeń zapytań przez ekontrol**
  (rej. 76: 550, blok 100: 24, programy 1246–1254: 4; ponowienie po ok. 0,3–0,45 s). Za każdym razem
  konwerter odebrał poprawną odpowiedź sterownika, a ekontrol mimo to ponowił: odpowiedź nie dotarła do
  ekontrol w całości. 96% powtórzeń wypada w ciągu 1 s od ruchu Node-RED (dla zapytań bez powtórzenia: 35%).
- Po zapisie przez ekontrol (zmiana w portalu) ekontrol od razu czyta ponownie wszystkie bloki (odstęp ok. 6 s).
- Rejestr 76: przez całe 45 min = 0 (1327 odczytów).
- ekontrol: timeout i ponowienie ok. 0,4–0,43 s (odczyt i zapis).

## Nagranie bez nadawania Node-RED 2026-12-10 18:54–19:09 (15 min): `captures/capture-20261210-185404*`

Użytkownik wyłączył w Node-RED nadawanie (`udp out`, grupa „Wysyłanie”). Porównanie ze skryptem
`compare_captures.py` (scratchpad; w etapie 2 warto przenieść podobne liczniki do statystyk listenera):

| na godzinę | 2026-12-09 (Node-RED nadaje) | 2026-12-10 (Node-RED nie nadaje) |
|---|---|---|
| powtórzenia zapytań ekontrol (< 1 s) | 788 | **0** |
| zapytania ekontrol bez odpowiedzi | 1,4 | 0 |
| śmieci / błędy CRC16 | 42 B / 1,4 | 0 / 0 |
| ramki do Node-RED (4→3) | 2652 | 0 |
| okres cyklu ekontrol | 54,5 s (6,1–57,2) | **56,6 s (56,5–56,9)** |

- 1056 ramek, wszystkie poprawne. ekontrol: 16 cykli po 14 bloków, rej. 76 co 3,1 s (289 odczytów, zawsze 0),
  zapis rej. 50–75 co 61,7 s (59,2–62,4). Brak ramek błędu i nagłówków 0x86.
- **Wniosek: drugi master na magistrali (Node-RED) powoduje kolizje z ekontrol.** Czekanie Node-RED na 500 ms
  ciszy nie wystarcza, bo ekontrol nie sprawdza zajętości łącza i co 3,1 s pyta o rej. 76.
  Ewentualny tryb aktywny albo zapis (etap 6) musi się synchronizować z ekontrol, np. nadawać tuż po
  odpowiedzi na rej. 76 (okno ok. 3 s) i poza seriami cyklu.
- Node-RED także bez nadawania dekoduje odpowiedzi na zapytania ekontrol: 16 JSON wzorcowych = 16 cykli.
  Nasłuch daje więc komplet danych co 56,6 s.
- Uwaga: przy wyłączonym nadawaniu nie działają zapisy Node-RED (automaty użytkownika: magazyn ciepła
  1246/1250/1254, CWU 1072, temp. magazynu 1258, bieg PV 1262; w nagraniu z 9.12 było 14 takich zapisów w 44 min).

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

## Wejścia T12 i T15 jako styki (2026-12-12, od użytkownika)

- Tryb wejścia T12 ustawia się w sterowniku: w portalu ekontrol `reg_2882` (select): 0 = czujnik temperatury,
  1 = termostat – rozwarcie grzanie, 2 = termostat – zwarcie grzanie. U użytkownika: **2**.
- Rejestru 2882 nie ma w liście parametrów ekontrol 2026 ani w nagraniach: ekontrol w zwykłym cyklu go nie czyta
  (czyta tylko 14 bloków 100–1452), więc **trybu nie znamy z magistrali** → wybór w opcjach integracji.
- Gdy wejście jest stykiem, rejestr temperatury pokazuje stan styku: −50,0 (surowe −500) = rozwarcie,
  130,0 (1300) = zwarcie; status (p184 dla T12, p190 dla T15): 3 = „za niska temperatura lub rozwarcie”,
  2 = „za wysoka temperatura lub zwarcie”. Obecny system (Node-RED/YAML): −50 → off, inaczej on (T12 i T15).
- T15 u użytkownika: czujnik przepływu S15 (styk). Rejestru trybu dla T15 nie znamy.
- **p1450 „Pomiar temperatury pokojowej” (CO1, czyli wejście T12) = tryb wejścia T12**, czytany przez ekontrol
  w bloku 1416 co ok. 57 s. U użytkownika p1450 = 2, tak jak `reg_2882` w portalu (mocna poszlaka, że to ten
  sam parametr; nie potwierdzone zmianą ustawienia). Opcje (lista 2026): 0 analogowy NTC5K, 1 cyfrowy termostat
  (= „termostat – rozwarcie grzanie”), 2 cyfrowy odwrócony (= „termostat – zwarcie grzanie”), 3 termostat
  roz. grzanie/chłodzenie, 4 termostat zw. grzanie/chłodzenie. Analogicznie p1122 (CO2, T13) i p1124 (CO3),
  u użytkownika 0. Dla T15 rejestru trybu brak → opcja w integracji.
- **Dzień tygodnia p123: 0 = poniedziałek … 6 = niedziela** (sprawdzone 2026-12-12 na nagraniach: środa
  2026-12-09 → 2, czwartek 2026-12-10 → 3). Lista producenta (0 = niedziela) jest błędna; poprawione
  w registers.py. Ważne dla programów godzinowych (Pn-Pt / So / Nd).
- **Format wersji (2026-12-13, od użytkownika):** p102 „Wersja oprogramowania” = 0x7502 = młodszy bajt 2,
  starszy 0x75 = 'u' → **„2u”**, tak jak w portalu ekontrol („Wersja programu: 2u”). p104 „Wersja sprzętu”
  = 0x6103 → „3a”. Funkcja `geco.format_version()`. Inne rejestry wersji nie mają tego formatu:
  p448 = 14, p482 „[dzień, miesiąc]” = 808 (może 08.08), p484/p486 = 0.

## Nadawanie przez drugiego mastera: test 2026-12-13 15:59 (`captures/probe-20261213-155935.jsonl`)

- Zapytanie odczytu bloku 100 jako **adres 5/4** (fiz. 5, log. 4; „numer dalej” niż Node-RED 3/3, fiz. 4 to
  sterownik) wysłane z VM (192.168.2.89) do konwertera 192.168.2.102:4196, w oknie ciszy po odczycie rej. 76.
  Wysyłanie Node-RED wyłączone.
- **Sterownik odpowiada na nieznany adres 5/4** (pełne 60 B bloku 100, ok. 40 ms po wysłaniu, licząc z
  przekazaniem przez Node-RED).
- **Konwerter przy Dest. Mode „Dynamic” NIE przełącza się na ostatniego nadawcę**: odpowiedź i cały dalszy ruch
  szły dalej do HA (192.168.2.122, Node-RED → VM), nic bezpośrednio z konwertera na VM. Node-RED nie stracił
  danych. Integracja na głównym HA może więc nadawać do konwertera, a odbierać przez przekazanie Node-RED (4198).
- 1 powtórzenie zapytania ekontrol w 44 s (rej. 76 odczytany 1,8 s po naszym zapytaniu, odpowiedź była, mimo to
  ponowienie po 0,4 s); nie nakładało się na naszą transakcję. Bez nadawania 2026-12-10: 0 w 15 min. Do
  zmierzenia na dłuższym odcinku w punkcie 3 (`repeated_requests`).

## Odpytywanie obok ekontrol: pomiar 2026-12-13 16:17 (`captures/poll-20261213-live.jsonl`, ~3 min)

- Ustawienia: VM, adres 5/4, co 20 s, okno = od odpowiedzi na rej. 76 (+50 ms ciszy) do `76 + 3,1 s - 0,3 s`,
  margines serii 0,3 s. Wynik: **18 powtórzeń ekontrol w 3 min** (~360/h), 5 naszych timeoutów, śmieci, NAK 0x86
  do adresu 5 (kolizja z naszym zapytaniem). Pomiar przerwany.
- **Wzór:** powtórzenia rej. 76 przez ekontrol 0,30 s i 0,41 s po jego odczycie, zawsze gdy zaczęliśmy nadawać
  zaraz (0,03–0,1 s) po odpowiedzi sterownika na ten odczyt. W cichych odstępach rytm idealny (3,11 s).
  **Wniosek: chwila tuż po odpowiedzi na rej. 76 to najgorszy moment** — ekontrol potrzebuje ok. 0,3–0,4 s ciszy
  po swojej transakcji (możliwe ramkowanie po dłuższej przerwie albo kontrola ciszy). Do sprawdzenia: nadawanie
  w środku odstępu (od ~0,6 s po odczycie 76 do ~0,4 s przed następnym).
- Seria ekontrol (blok 100 co ~56,3 s) przewidziana z błędem ~0,2 s; margines 0,3 s za mały → seria
  powtórzona 3 razy. Potrzebny margines ~1 s. Zapis bloku 50 przez ekontrol (co ~61,7 s) też trzeba omijać.

## Odpytywanie obok ekontrol: pomiar nr 2, 2026-12-13 16:44–16:59 (`captures/poll-20261213-live2.jsonl`)

- Ustawienia: VM, adres 5/4, co 20 s; okno od 0,6 s po odczycie rej. 76 do 0,4 s przed następnym; omijanie
  serii (blok 100) i zapisu (blok 50) z marginesem 1 s; nauka po starcie (seria + zapis). Node-RED nie nadawał.
- **Wynik:** nasze 43 cykle, 610/610 odpowiedzi, 0 timeoutów; magistrala: 0 zniekształconych datagramów, 0 NAK
  (0x86), 0 CRC, 0 zapytań bez odpowiedzi; ekontrol: 225/225 odczytów danych z odpowiedzią, 17 serii, 14 zapisów.
- **Powtórzenia ekontrol: 132 (131 × rej. 76, 1 × blok 100), wszystkie po naszym ruchu, 0 przed nim.** To NIE
  kolizje: nasz ruch kończył się ~0,6 s przed odczytem ekontrol, sterownik odpowiadał od razu, a ekontrol i tak
  ponawiał swoje najbliższe zapytanie po 0,30 s i 0,41 s. **ekontrol ponawia najbliższe zapytanie po zobaczeniu
  innego mastera na magistrali** (ten sam wzór był przy Node-RED). Skutek: ~2 dodatkowe krótkie odczyty rej. 76
  na każdy nasz cykl; dane ekontrol nienaruszone.
- Porównanie: Node-RED (2026-12-09): ~800 powtórzeń/h, ~33/h ponowionych odczytów bloku 100, zniekształcone
  ramki i NAK. Integracja (2026-12-13, nr 2): ~528/h (prawie same odczyty rej. 76), 4/h bloku 100, zero
  zniekształceń. **Prawdziwe kolizje wyeliminowane.** Mniej dodatkowych odczytów ekontrol = rzadsze odpytywanie.
- Diagnostyka: `repeated_requests` > 0 przy `unanswered_requests` = 0, `junk_bytes` = 0 i `crc_errors` = 0
  oznacza reakcję ekontrol na drugiego mastera, nie kolizje (do opisania w README).
- **Analiza odstępów (po pomiarze nr 2):** powtórzenie ekontrol pojawia się po 78 z 79 odstępów między odczytami
  rej. 76, w których był nasz ruch, i po 0 ze 194 odstępów bez naszego ruchu. Liczba powtórzeń ≈ 2 × liczba
  odstępów, w których nadawaliśmy, niezależnie od liczby naszych zapytań w odstępie. Cykl trwał ~3,2 s i zajmował
  2 odstępy, bo zaczynał się w środku okna. Odpowiedzi na nasze zapytania co ~0,11 s (p90 0,13 s), więc 14 bloków
  to ~1,7 s i mieszczą się w jednym oknie (2,1 s). **Decyzja użytkownika: pełny odczyt w jednym odstępie**
  (nie po 2 bloki na odstęp jak Node-RED): poller czeka na okno z czasem ≥ 14 × uczony czas zapytania.

## Odpytywanie obok ekontrol: pomiar nr 3, 2026-12-13 17:27–17:37 (`captures/poll-20261213-live3.jsonl`)

- Ustawienia jak w nr 2, ale pełny odczyt w jednym odstępie; co 20 s od początku naszego cyklu; Node-RED nie nadawał.
- **Wynik:** 29 cykli, 406/406 odpowiedzi, 0 timeoutów, cykl 1,4–1,5 s, zawsze 1 odstęp. **Powtórzenia ekontrol: 60
  w 10 min ≈ 360/h (było ~528/h), ≈ 2,07 na cykl**, zgodnie z przewidywaniem.
- Raz seria ekontrol zaczęła się ~1 s wcześniej, niż przewidywał `EkontrolSync`, w środku naszego cyklu: ostatni blok
  (1416) poczekał do końca serii, bez kolizji. Seria wchodzi w miejsce zwykłego odczytu rej. 76; ekontrol ponowił
  blok 100 dwa razy (reakcja na nasz odstęp).
- 1 zniekształcona ramka: odpowiedź sterownika do ekontrol na rej. 76 z pierwszym bajtem 0x79 zamiast 0x69
  (jeden bit), w odstępie bez naszego ruchu (nasz ostatni ruch 5 s wcześniej): zakłócenie linii/konwertera, nie my.
- **3 zdublowane odpowiedzi do nas** (w nr 2 też 3 na 613): sterownik odpowiedział dwa razy na jedno nasze
  zapytanie (wysłaliśmy dokładnie 406). Dwa duplikaty identyczne (po 63 ms i po 1,16 s), jeden ze świeżymi danymi
  po 1,11 s. Podejrzenie: konwerter w trybie Multi-host (Instruction Time out 224 ms) powtarza nasze zapytanie.
  Nieszkodliwe (0 kolizji); do sprawdzenia później (np. Multi-host wyłączony, gdy nadaje tylko integracja).
- Błąd startu: dwa cykle 4 s po sobie zaraz po nauce (`run()` odejmował czas nauki od interwału). Naprawione
  nowym harmonogramem.
- **Wniosek użytkownika:** odczyt tuż przed serią ekontrol lub po niej nic nie daje, bo seria czyta te same bloki.
  **Harmonogram od 2026-12-13:** interwał liczy się od ostatniego pełnego odczytu, naszego albo ukończonej serii
  ekontrol; nasze odczyty równo między seriami (`ceil(okres/interwał) − 1`, przy 20 s: 2 co ~18,9 s, ~127/h zamiast
  180/h), odczyt wypadający < ½ odstępu przed serią pomijany; interwał ≥ okres serii = brak odczytów.

## Odpytywanie obok ekontrol: pomiar nr 4, 2026-12-13 18:00–18:10 (`captures/poll-20261213-live4.jsonl`)

- Nowy harmonogram (siatka od serii ekontrol, 2 odczyty między seriami przy 20 s); Node-RED nie nadawał.
- **Wynik:** 19 cykli (~114/h zamiast 180/h), 266/266, 0 timeoutów, 0 śmieci, 0 CRC, 0 zapytań ekontrol bez
  odpowiedzi. **Powtórzenia ekontrol: 39 w 10 min ≈ 234/h** (nr 3: ~360/h, nr 2: ~528/h, Node-RED: ~800/h).
- Odczyty +18,9–21,3 s i +37,7–42,7 s po początku serii, nigdy zaraz po niej (pierwszy po starcie +29,6 s).
- 1 cykl w 2 odstępach: zaczął się 1,25 s po oknie, bo `request_time` (zapytanie→odpowiedź + przerwa, ~0,09 s)
  zaniżał rzeczywisty odstęp między zapytaniami (~0,11 s). Poprawka: `request_time` uczony z odstępu
  wysłanie→wysłanie w jednym odczycie (tylko gdy < timeout). Rzeczywisty cykl 14 bloków: 1,4–1,5 s.
- 1 zdublowana odpowiedź do nas (267 na 266 zapytań), jak w nr 2 i 3.

## Integracja 1.0.0b2 na RPi, odpytywanie przy ekontrol: nagranie 2026-12-13 19:00–19:05 (`captures/rpi-20261213-poll.jsonl`)

- Nagrane biernie z VM (Node-RED przekazuje ramki). RPi (HA testowy) w trybie „odpytywanie przy ekontrol”, adres
  5/4, interwał 20 s. Node-RED: odpytywanie bloków wyłączone, została tylko zmiana parametrów (zapis na żądanie).
- **Wynik:** 11 cykli, 154/154 odpowiedzi (bez zdublowanych), cykl 1,15–1,23 s (szybciej niż z VM: 1,4–1,5 s),
  każdy w 1 odstępie. Odczyty +18,8–20,9 s i +38,0–39,9 s po początku serii ekontrol, nigdy zaraz po niej.
  Powtórzenia ekontrol 22 w 295 s (2,0 na cykl, ~270/h przy tym oknie nagrania), 0 zapytań ekontrol bez
  odpowiedzi, 0 śmieci, 0 CRC, 0 odpowiedzi z błędem. Node-RED (adres 3) w tym czasie nic nie nadał.
- Zapis z Node-RED na żądanie nie jest zsynchronizowany z ekontrol ani z integracją: przy rzadkich zmianach
  parametrów możliwa pojedyncza kolizja (do sprawdzenia przy okazji; docelowo zapis w integracji, etap 6).
