# Hewalex heat pump: custom integration for Home Assistant

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ratajczykmarcin&repository=ha-hewalex&category=integration)

> **Unofficial project.** This is a community-made custom integration. It is not affiliated with,
> endorsed, supported or authorized by Hewalex. "Hewalex" and "PCCO" are trademarks of their owner and
> are used here only to identify the devices this integration works with. Use it at your own risk.

Custom integration for **Hewalex PCCO heat pumps with the G-426 controller**. It reads the heat pump's
data from the RS485 bus through an RS485-to-Ethernet converter and shows it in Home Assistant. Tested on
a **PCCO SPLIT 13 kW** heat pump with controller software version **2u**.

**[Polski opis niżej](#polski)**

> **Status: version 2.0.** All known values are available. Settings of hot water, circuit 1, heat
> storage and the heaters can be written once this is turned on in the options.

## How it works

```
Home Assistant (this integration)
   │ UDP
RS485-to-Ethernet converter
   │ RS485
G-426 controller (port RS485-2, terminals 3, 4)
   │ RS485, the same terminals
ekontrol module (polls the controller)
```

The **ekontrol** module is the bus master: about once a minute it reads all values from the controller.
The converter forwards everything it hears on the bus to Home Assistant over UDP. In the default mode
the integration **only listens** and sends nothing, so it does not disturb ekontrol or the heat pump.
In a polling mode the integration also sends requests the other way. It can also ask the controller for
data on its own, without ekontrol (**not tested on a real device yet**), see [Modes](#modes). With
**writing settings** turned on it can also change settings, see [Writing settings](#writing-settings).

## Requirements

- Home Assistant 2026.3 or newer, with the **Marketplace** (built in since Home Assistant 2026.11) or
  [HACS](https://hacs.xyz/) on older versions.
- An RS485-to-Ethernet converter connected to the controller's **RS485-2** port, in parallel with the
  ekontrol module (see [Wiring](#wiring)). Tested with **Waveshare RS485 TO ETH (B)**.

## Wiring

> **IMPORTANT:** Switch off the power of the heat pump controller before connecting any wires!

In the heat pump controller (G-426 module), find the communication connector **RS485-2** (terminals
**3, 4**). It is the same connector the panel uses to talk to the ekontrol modem: connect the converter
in parallel to the same terminals. Connection: converter (gateway) – panel – ekontrol.

## Converter settings

Settings of a working installation with **Waveshare RS485 TO ETH (B)** (firmware V1.452).

**Required**

| Setting | Value |
|---|---|
| Work Mode | UDP |
| Device IP | the IP address of the device (the converter) |
| Destination IP (Vircom: Dest. IP) | the IP address of your Home Assistant |
| Destination Port (Vircom: Dest. Port) | 4196, or the port you set in the integration |
| Baud Rate, Databits, Parity, Stopbits | 38400, 8, None, 1 (8N1) |
| Flow control | None |
| Protocol (web: Multi-Host Settings; Vircom: Transfer Protocol) | None: bytes are passed unchanged, no Modbus conversion |
| Device Port | 4196; only for the polling modes: the integration sends its requests to this port |

**Framing rule** (Vircom → Framing Rule): when the converter closes a UDP datagram.

| Setting | Value | Why |
|---|---|---|
| Max Interval | 3 ms | a datagram goes out after 3 ms of silence on the bus |
| Max Frame Length | 1300 bytes | more than any frame (the longest is 80 bytes) |

The integration also copes with frames glued together or split between datagrams.

**Multi-host** (web: Multi-Host Settings; Vircom: More Advanced Settings → RS485 Multi-Host Support
Settings). These settings only matter when something *transmits* through the converter: the mode Polling
next to ekontrol.

| Setting | Value |
|---|---|
| Enable Multi-host | Yes |
| Instruction Time out (Vircom: maximum wait time of RS485 query command) | 224 ms |
| RS485 Conflict Time Gap (Vircom: RS485 bus conflict detection) | on, 20 ms: send only after the bus has been idle for 20 ms |

## Installation

1. Click the **Open in Marketplace** button above, or add `https://github.com/ratajczykmarcin/ha-hewalex`
   as a custom repository of type **Integration** in the Marketplace (HACS).
2. Open **Hewalex (custom integration)** in the Marketplace and click **Download**.
3. Restart Home Assistant.

## Configuration

[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=hewalex)

1. Click the button above, or go to **Settings → Devices & services → Add integration** and choose
   **Hewalex (custom integration)**.
2. Enter the **UDP port for incoming data** (4196 by default), optionally the **Sender IP address**,
   and choose the **Mode** (see [Modes](#modes); listen only by default).
3. In the polling modes, enter in the same form the **Converter IP address for requests** and the
   **Converter port for requests**: the integration sends its requests there. The **Polling interval**
   and the integration's **physical and logical address** have defaults; you can change them in the
   same form or later in the options.
4. The integration listens for up to 90 s until the controller's serial number shows up on the bus,
   then creates the device. In the mode without ekontrol it first listens for 10 s whether ekontrol is
   there after all (if so, it sends nothing and asks you to choose another mode), then asks the
   controller for the serial number itself. If nothing usable arrives, the form shows what it saw (no
   data, a different sender, no Hewalex frames, no answer with the serial number, and in the mode
   without ekontrol: ekontrol on the bus or no answer from the controller).

The UDP port must not be used by anything else on the Home Assistant host.

**Configuration fields** (the same in the integration options, the gear icon):

| Field | What to enter |
|---|---|
| UDP port for incoming data | the port the converter sends data to (in the converter: Destination Port), 4196 by default |
| Sender IP address | usually the converter's IP address; if another device forwards the data, its address; empty = data from any sender |
| Unavailable after (minutes without data) | 5 by default |
| Input T15 is a contact | on by default (flow switch S15) |
| Mode | see [Modes](#modes) |
| Converter IP address for requests | polling modes only: the converter's address (in the converter: Device IP) |
| Converter port for requests | polling modes only: in the converter Device Port, 4196 by default |
| Polling interval (seconds) | the longest time between two full reads, at least 20, 20 by default |
| Physical and logical address of the integration | the integration's own address for the communication protocol, 5 and 4 by default |
| Write settings | only in the options: off by default, see [Writing settings](#writing-settings) |

### Modes

| Mode | What the integration does |
|---|---|
| **Listen only** (default) | Only listens; ekontrol polls the controller. Nothing is sent to the bus. |
| **Polling next to ekontrol** | Also reads all values itself, only in the quiet moments between ekontrol's requests, and spread between ekontrol's own full reads (about once a minute), so the data is never older than the interval. Tested on the real bus. |
| **Without ekontrol** (**not tested on a real device yet**) | Only the converter is connected to the controller: the integration is the only device asking for data and reads all values every interval. If ekontrol is heard after all, the integration keeps to its quiet moments and writes a warning to the log. |

### Writing settings

Off by default. Turn on **Write settings** in the integration options (the gear icon). It needs the
**Converter IP address for requests** and the **Converter port for requests**, also in the listen-only
mode. The values in the table are then input boxes and switches in the device's *Controls* group,
instead of sensors (their IDs change from `sensor.…` or `binary_sensor.…` to `number.…` or
`switch.…`). Without writing, the same values are shown as sensors by default, to watch them.

#### Values that can be changed

| Value | Register | Range |
|---|---|---|
| Heat pump enabled | 1000 | on / off (off stops all heating) |
| Hot water set temperature, comfort | 1070 | 10–65 °C, step 1 |
| Hot water set temperature, eco | 1072 | 10–65 °C, step 1 |
| Hot water hysteresis | 1012 | 4–15 °C, step 1 |
| Hot water heating enabled | 1160 | on / off |
| Guest mode, hot water | 1372 | on / off (the controller ends it once the water is heated) |
| Circuit 1 enabled | 1172 | on / off |
| Heating curve, circuit 1 | 1192 | 0–12 |
| Curve correction, circuit 1 | 1222 | −5 to 7 °C, step 0.1 |
| Minimum supply temperature from curve, circuit 1 | 1234 | 11–64 °C, step 1, below the maximum |
| Maximum supply temperature from curve, circuit 1 | 1236 | 25–65 °C, step 1, above the minimum |
| Room temperature, circuit 1, comfort | 1176 | 10–30 °C, step 0.1 |
| Room temperature, circuit 1, eco | 1178 | 10–30 °C, step 0.1 |
| Heating hysteresis | 1022 | 4–15 °C, step 1 |
| Heat storage program | 1246, 1250, 1254 | on = all hours of every day, off = none |
| Heat storage water temperature (T2) | 1258 | 25–65 °C, step 1 |
| Maximum compressor gear for PV and heat storage | 1262 | 1–10 |
| Hot water heater enabled | 1370 | on / off |
| Bivalent temperature, hot water (heater below it) | 1378 | −20 to 50 °C, step 1 |
| Heating heater enabled | 1410 | on / off |
| Bivalent temperature, heating (heater below it) | 1414 | −20 to 50 °C, step 1 |

- The integration sends the write in a quiet moment between ekontrol's requests and checks it by
  reading the value back: the entity shows the value the controller confirmed. If the write fails,
  Home Assistant says why.
- A change made on the panel or in the ekontrol portal shows up in the entity too, at ekontrol's next
  full read (about once a minute).
- The **heat storage program** switch shows whether the program is active now (by the controller's
  clock), so hours set in the ekontrol portal show too (its attributes list the hours of each day
  group). Switching overwrites them. The *Heat storage* sensor shows whether the storage is running,
  the *Guest mode* sensor whether the guest mode is running.
- Change settings only when needed (not every minute from an automation): the controller keeps them
  in its memory.

## Entities

Every one of the 354 known controller registers is available, with English and Polish names. About
75 entities are enabled by default (the values most people use); the rest are created disabled and can
be enabled in Home Assistant (entity settings → Enabled).

- **Enabled by default:** temperatures T1–T14, outdoor unit values, compressor and condenser pump gear,
  controller and operating state, set temperatures and the main hot water and heating settings, the
  required room temperature of circuit 1 (comfort and eco), PV
  cooperation, heat storage, guest mode, pumps, valve and heaters, high tariff, the heat storage
  program, a summary **Alarm**, the **controller time** (date and time to the minute, e.g.
  "2026-12-13 10:15") and a diagnostic **Connection**. The device page shows the software and hardware
  versions like the ekontrol portal does (for example "2u").
- **Settings** (diagnostic sensors).
- **Room inputs T12 and T13** can be thermostats. The integration reads the controller's setting (room
  measurement of circuit 1 and 2): in thermostat mode a *Room thermostat* sensor shows the heating
  demand, and the temperature shows the value from the controller (−50.0 or 130.0 °C).
- **Input T15** is a contact by default (flow switch S15) and shown as *Flow switch S15*. If a
  temperature sensor is connected to T15, turn off *Input T15 is a contact* in the integration options.
- A temperature of −50.0 °C or 130.0 °C from the controller means an open or short circuit (no sensor).
- **Hourly programs** are *on* when the program is active now (by the controller's clock); their
  attributes list the active hours for Monday–Friday, Saturday and Sunday.
- **Alarm** is on when any alarm bit is set; its `active` attribute lists them.
- **Attributes**: `value` (the number behind the state), `raw_value` (the value read directly from
  the register), `adr` (register address), `name` (register
  name), `action` (`r` read, `r/w` read and write), `b` (bytes), `multiplier`, `unit`; for settings also
  `min`, `max` and `step`, for named states `form_array` (the state names), for bits `array_bits_text`
  (the bit descriptions).
- **Last data** shows when controller data last arrived (to the second), also during an outage.

## Diagnostics

**Settings → Devices & services → Hewalex → ⋮ → Download diagnostics** (without the serial number).

## Development

- Python 3.14, `pip install -r requirements_dev.txt`, then `pytest` and `ruff check .`.
- The tests run Home Assistant's test harness and work on Windows too (see `tests/conftest.py`).
- `tools/` has helpers that only listen: `capture.py` (record traffic), `analyze.py` (summarize a
  recording), `replay.py` (replay a recording to a local port; it refuses non-local targets so it never
  feeds a converter) and `listen.py` (live view of value changes and bus health).
- Helpers that transmit, only with `--i-know-this-transmits`: `listen.py --poll IP:port` (polls like the
  mode next to ekontrol) and `probe.py` (a single read request, to check a converter).
- `simulator.py` plays a converter with the controller (answers from a recording), optionally with
  ekontrol's traffic, so polling can be tried without the bus.
- Releases: add changes under `[Unreleased]` in `CHANGELOG.md`, run `tools/release.py X.Y.Z` (bumps
  `manifest.json` and the changelog), commit, tag `vX.Y.Z`, push, then create the GitHub release from
  the tag with the text from `tools/release.py --notes X.Y.Z`.
- Betas: `tools/release.py X.Y.ZbN` (also `aN`, `rcN`), and tick "Set as a pre-release" on GitHub.
  Only installations with the repository's pre-release switch turned on get them. The stable `X.Y.Z`
  gathers the changelog sections of all its betas.

## License

[MIT](LICENSE)

---

## Polski

> **Projekt nieoficjalny.** To integracja stworzona przez społeczność. Nie jest powiązana z firmą Hewalex
> ani przez nią autoryzowana, popierana czy wspierana. Nazwy „Hewalex” i „PCCO” są znakami towarowymi ich
> właściciela i służą tu wyłącznie do wskazania urządzeń, z którymi integracja współpracuje. Używasz tej integracji
> na własne ryzyko.

Integracja dla **pomp ciepła Hewalex PCCO ze sterownikiem G-426**. Odczytuje dane pompy z magistrali
RS485 przez konwerter RS485-Ethernet i pokazuje je w Home Assistant. Testowana na pompie **PCCO SPLIT
13 kW** z oprogramowaniem sterownika w wersji **2u**.

> **Wersja 2.0.** Dostępne są wszystkie znane wartości. Po włączeniu w opcjach można zapisywać
> nastawy CWU, obiegu CO1, magazynu ciepła i grzałek.

**Jak to działa.** Masterem magistrali jest moduł **ekontrol**: mniej więcej raz na minutę odczytuje
wszystkie wartości ze sterownika. Konwerter przesyła do Home Assistanta przez UDP wszystko, co słyszy na
magistrali. W trybie tym integracja **tylko słucha** i nic nie wysyła, więc nie zakłóca pracy ekontrol ani
pompy.
W trybie z odpytywaniem integracja wysyła też zapytania w drugą stronę. Opcjonalnie może też sama pytać sterownik o dane: sterowanie bez ekontrol (**jeszcze nie
testowane na prawdziwym urządzeniu**), zob. [Tryby pracy](#tryby-pracy). Po włączeniu **zapisu nastaw**
może też zmieniać nastawy, zob. [Zapis nastaw](#zapis-nastaw).

**Wymagania:** Home Assistant 2026.3 lub nowszy z **Marketplace** (wbudowany od Home Assistant 2026.11)
albo z HACS w starszych wersjach, konwerter RS485-Ethernet (sprawdzony: Waveshare RS485 TO ETH (B))
podłączony do portu **RS485-2** sterownika równolegle z modułem ekontrol (zob.
[Podłączenie przewodów](#podłączenie-przewodów)).

### Podłączenie przewodów

> **WAŻNE:** Przed podłączaniem przewodów wyłącz zasilanie sterownika pompy ciepła dla bezpieczeństwa!

W sterowniku pompy ciepła (moduł G-426) znajdź złącze komunikacyjne **RS485-2** (zaciski **3, 4**). To jest
to samo złącze, którym panel komunikuje się z modemem ekontrol: konwerter wpinamy równolegle pod te same
zaciski. Połączenie: konwerter (bramka) – panel – ekontrol.

### Ustawienia konwertera

Ustawienia działającej instalacji z **Waveshare RS485 TO ETH (B)** (firmware V1.452).

**Wymagane**

| Ustawienie | Wartość |
|---|---|
| Work Mode | UDP |
| Device IP | adres IP urządzenia (konwertera) |
| Destination IP (Vircom: Dest. IP) | adres IP Home Assistanta |
| Destination Port (Vircom: Dest. Port) | 4196 albo port ustawiony w integracji |
| Baud Rate, Databits, Parity, Stopbits | 38400, 8, None, 1 (8N1) |
| Flow control | None |
| Protocol (WWW: Multi-Host Settings; Vircom: Transfer Protocol) | None: bajty bez zmian, bez konwersji Modbus |
| Device Port | 4196; tylko dla trybów z odpytywaniem: na ten port integracja wysyła zapytania |

**Reguła ramkowania** (Vircom → Framing Rule), czyli kiedy konwerter zamyka datagram UDP:

| Ustawienie | Wartość | Dlaczego |
|---|---|---|
| Max Interval | 3 ms | datagram wychodzi po 3 ms ciszy na magistrali|
| Max Frame Length | 1300 bajtów | więcej niż jakakolwiek ramka (najdłuższa ma 80 bajtów) |

Integracja radzi sobie też z ramkami sklejonymi albo podzielonymi między datagramy.

**Multi-host** (WWW: Multi-Host Settings; Vircom: More Advanced Settings → RS485 Multi-Host Support
Settings). Te ustawienia mają znaczenie tylko wtedy, gdy coś *nadaje* przez konwerter: tryb Odpytywanie przy ekontrol.

| Ustawienie | Wartość |
|---|---|
| Enable Multi-host | Yes |
| Instruction Time out (Vircom: maximum wait time of RS485 query command) | 224 ms |
| RS485 Conflict Time Gap (Vircom: RS485 bus conflict detection) | włączone, 20 ms: nadawanie dopiero po 20 ms ciszy na magistrali |


### Instalacja

1. Kliknij przycisk **Open in Marketplace** na górze strony albo dodaj w Marketplace (HACS)
   `https://github.com/ratajczykmarcin/ha-hewalex` jako własne repozytorium typu **Integration**.
2. Otwórz **Hewalex (custom integration)** w Marketplace i kliknij **Download**.
3. Uruchom ponownie Home Assistanta.

### Konfiguracja

1. Kliknij przycisk **Add integration** w sekcji Configuration albo wybierz **Ustawienia → Urządzenia
   oraz usługi → Dodaj integrację → Hewalex (custom integration)**.
2. Podaj **Port UDP do odbioru danych** (domyślnie 4196), opcjonalnie **Adres IP nadawcy danych**
   i wybierz **Tryb pracy** (zob. [Tryby pracy](#tryby-pracy); domyślnie tylko nasłuch).
3. W trybach z odpytywaniem podaj w tym samym formularzu **Adres IP konwertera do zapytań** i **Port
   konwertera do zapytań**: tam integracja wysyła zapytania. **Interwał odpytywania** oraz **adres
   fizyczny i logiczny integracji** mają wartości domyślne; można je zmienić w tym samym formularzu albo
   później w opcjach.
4. Integracja słucha do 90 s, aż na magistrali pojawi się numer seryjny sterownika, i tworzy urządzenie.
   W trybie bez ekontrol najpierw przez 10 s sprawdza, czy ekontrol jednak jest (jeśli tak, nic nie wysyła
   i prosi o wybór innego trybu), a potem sama pyta sterownik o numer seryjny.
   Jeśli nic użytecznego nie przyjdzie, formularz pokaże, co było widać (brak danych, inny nadawca,
   brak ramek Hewalex, brak odpowiedzi z numerem seryjnym, a w trybie bez ekontrol: ekontrol na
   magistrali albo brak odpowiedzi sterownika).

Port UDP nie może być zajęty przez nic innego na hoście Home Assistanta.

**Pola konfiguracji** (te same w opcjach integracji, koło zębate):

| Pole | Co wpisać |
|---|---|
| Port UDP do odbioru danych | port, na który konwerter wysyła dane (w konwerterze: Destination Port), domyślnie 4196 |
| Adres IP nadawcy danych | zwykle adres IP konwertera; jeśli dane przekazuje inne urządzenie, jego adres; puste = dane od każdego nadawcy |
| Niedostępne po (minuty bez danych) | domyślnie 5 |
| Wejście T15 to styk | domyślnie włączone (czujnik przepływu S15) |
| Tryb pracy | zob. [Tryby pracy](#tryby-pracy) |
| Adres IP konwertera do zapytań | tylko tryby z odpytywaniem: adres konwertera (w konwerterze: Device IP) |
| Port konwertera do zapytań | tylko tryby z odpytywaniem: w konwerterze Device Port, domyślnie 4196 |
| Interwał odpytywania (sekundy) | najdłuższy czas między dwoma pełnymi odczytami, co najmniej 20, domyślnie 20 |
| Adres fizyczny i logiczny integracji | własny adres integracji dla protokołu komunikacyjnego, domyślnie 5 i 4 |
| Zapis nastaw | tylko w opcjach: domyślnie wyłączone, zob. [Zapis nastaw](#zapis-nastaw) |

### Tryby pracy

| Tryb | Co robi integracja |
|---|---|
| **Tylko nasłuch** (domyślny) | Tylko słucha; sterownik odpytuje ekontrol. Nic nie jest wysyłane na magistralę. |
| **Odpytywanie przy ekontrol** | Dodatkowo sama odczytuje wszystkie wartości, wyłącznie w chwilach ciszy między zapytaniami ekontrol i pomiędzy jego własnymi pełnymi odczytami (mniej więcej raz na minutę), tak żeby dane nie były starsze niż interwał. Sprawdzone na prawdziwej magistrali. |
| **Bez ekontrol** (**jeszcze nie testowane na prawdziwym urządzeniu**) | Do sterownika jest podłączony tylko konwerter: integracja jako jedyna pyta o dane i odczytuje wszystko co interwał. Jeśli jednak usłyszy ekontrol, trzyma się jego chwil ciszy i zapisuje ostrzeżenie w logu. |

### Zapis nastaw

Domyślnie wyłączony. Włącz **Zapis nastaw** w opcjach integracji (koło zębate). Wymaga **Adresu IP
konwertera do zapytań** i **Portu konwertera do zapytań**, także w trybie tylko nasłuchu. Wartości
z tabeli są wtedy polami i przełącznikami w grupie *Sterowanie* urządzenia, zamiast sensorów (ich
identyfikator zmienia się z `sensor.…` albo `binary_sensor.…` na `number.…` albo `switch.…`). Bez zapisu
te same wartości są domyślnie widoczne jako sensory, do podglądu.

#### Wartości do zmiany

| Wartość | Rejestr | Zakres |
|---|---|---|
| Włączenie pompy ciepła | 1000 | włączona / wyłączona (wyłączona nic nie grzeje) |
| Temperatura zadana CWU, komfort | 1070 | 10–65 °C, krok 1 |
| Temperatura zadana CWU, ekonomiczny | 1072 | 10–65 °C, krok 1 |
| Histereza załączenia CWU | 1012 | 4–15 °C, krok 1 |
| Grzanie CWU włączone | 1160 | włączone / wyłączone |
| Tryb gościa CWU | 1372 | włączony / wyłączony (sterownik kończy go po nagrzaniu wody) |
| Obieg CO1 włączony | 1172 | włączony / wyłączony |
| Numer krzywej grzania obwodu CO1 | 1192 | 0–12 |
| Korekta krzywej obwodu CO1 | 1222 | −5 do 7 °C, krok 0,1 |
| Minimalna temperatura zasilania z krzywej obwodu CO1 | 1234 | 11–64 °C, krok 1, niższa od maksymalnej |
| Maksymalna temperatura zasilania z krzywej obwodu CO1 | 1236 | 25–65 °C, krok 1, wyższa od minimalnej |
| Wymagana temperatura pokojowa CO1, komfort | 1176 | 10–30 °C, krok 0,1 |
| Wymagana temperatura pokojowa CO1, ekonomiczny | 1178 | 10–30 °C, krok 0,1 |
| Histereza załączenia CO | 1022 | 4–15 °C, krok 1 |
| Program czasowy magazynu ciepła | 1246, 1250, 1254 | włączony = wszystkie godziny każdego dnia, wyłączony = żadna |
| Żądana temperatura wody magazynu ciepła (T2) | 1258 | 25–65 °C, krok 1 |
| Maksymalny bieg sprężarki dla PV i magazynu ciepła | 1262 | 1–10 |
| Grzałka CWU włączona | 1370 | włączona / wyłączona |
| Temperatura biwalentna CWU (grzałka poniżej) | 1378 | −20 do 50 °C, krok 1 |
| Grzałka CO włączona | 1410 | włączona / wyłączona |
| Temperatura biwalentna CO (grzałka poniżej) | 1414 | −20 do 50 °C, krok 1 |

- Integracja wysyła zapis w chwili ciszy między zapytaniami ekontrol i sprawdza go odczytem: encja
  pokazuje wartość potwierdzoną przez sterownik. Gdy zapis się nie uda, Home Assistant pokaże dlaczego.
- Zmiana na panelu albo w portalu ekontrol też pojawi się w encji, przy najbliższym pełnym odczycie
  ekontrol (mniej więcej raz na minutę).
- Przełącznik **programu magazynu ciepła** pokazuje, czy program działa teraz (według zegara
  sterownika), więc widać też godziny ustawione w portalu ekontrol (atrybuty podają godziny każdej
  grupy dni). Przełączenie nadpisuje te godziny. Czujnik *Magazyn ciepła* pokazuje, czy magazyn
  pracuje, a czujnik *Tryb gości*, czy trwa tryb gościa.
- Zmieniaj nastawy tylko wtedy, gdy trzeba (nie co minutę z automatyzacji): sterownik zapamiętuje je
  na stałe.

### Encje

Dostępny jest każdy z 354 znanych rejestrów sterownika, z nazwami po polsku i angielsku. Około 75 encji
jest domyślnie włączonych (najczęściej używane wartości); pozostałe są utworzone jako wyłączone i można je
włączyć w Home Assistant (ustawienia encji → Włączona).

- **Domyślnie włączone:** temperatury T1–T14, wartości jednostki zewnętrznej, bieg sprężarki i pompy
  skraplacza, stan sterownika i stan pracy, temperatury zadane i główne ustawienia CWU i CO, wymagana
  temperatura pokojowa CO1 (komfort i ekonomiczny), współpraca z PV,
  magazyn ciepła, tryb gości, pompy, zawór i grzałki, wysoka taryfa, program magazynu ciepła, zbiorczy
  **Alarm**, **czas sterownika** (data i godzina co do minuty, np. „2026-12-13 10:15”) i diagnostyczne
  **Połączenie**. Strona urządzenia pokazuje wersje
  oprogramowania i sprzętu tak jak portal ekontrol (np. „2u”).
- **Ustawienia** (sensory diagnostyczne).
- **Wejścia T12 i T13** mogą być termostatami. Integracja odczytuje ustawienie sterownika (pomiar
  temperatury pokojowej CO1 i CO2): w trybie termostatu czujnik *Termostat pokojowy* pokazuje żądanie
  grzania, a temperatura pokazuje wartość ze sterownika (−50,0 albo 130,0 °C).
- **Wejście T15** jest domyślnie stykiem (czujnik przepływu S15) i pokazywane jako *Czujnik przepływu S15*. Jeśli do
  T15 jest podłączony czujnik temperatury, wyłącz w opcjach integracji *Wejście T15 to styk*.
- −50,0 °C albo 130,0 °C ze sterownika to rozwarcie albo zwarcie (brak czujnika).
- **Programy godzinowe** są *włączone*, gdy program jest aktywny teraz (według zegara sterownika); atrybuty
  podają aktywne godziny dla Pn–Pt, soboty i niedzieli.
- **Alarm** jest włączony, gdy ustawiony jest jakikolwiek bit alarmu; atrybut `active` je wymienia.
- **Atrybuty**: `value` (liczba stojąca za stanem), `raw_value` (wartość odczytana bezpośrednio
  z rejestru), `adr` (adres rejestru), `name` (nazwa rejestru),
  `action` (`r` odczyt, `r/w` odczyt i zapis), `b` (liczba bajtów), `multiplier` (mnożnik), `unit`
  (jednostka); przy nastawach także `min`, `max` i `step`, przy stanach `form_array` (nazwy stanów),
  przy bitach `array_bits_text` (opisy bitów).
- **Ostatnie dane** pokazują, kiedy ostatnio przyszły dane sterownika (co do sekundy), także podczas przerwy.

**Diagnostyka:** **Ustawienia → Urządzenia oraz usługi → Hewalex → ⋮ → Pobierz diagnostykę** (bez numeru
seryjnego).
