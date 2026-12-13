# Hewalex heat pump: custom integration for Home Assistant

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ratajczykmarcin&repository=ha-hewalex&category=integration)

> **Unofficial project.** This is a community-made custom integration. It is not affiliated with,
> endorsed, supported or authorized by Hewalex. "Hewalex" and "PCCO" are trademarks of their owner and
> are used here only to identify the devices this integration works with. Use it at your own risk.

Custom integration for **Hewalex PCCO heat pumps with the G-426 controller**. It reads the heat pump's
data from the RS485 bus through an RS485-to-Ethernet converter and shows it in Home Assistant.

**[Polski opis niżej](#polski)**

> **Status: beta of version 1.0.** All known values are available. Read-only: no settings can be changed
> yet.

## How it works

```
G-426 controller  <── RS485 ──>  ekontrol module  (polls the controller, talks to Hewalex servers)
                        │
                 RS485-to-Ethernet converter  <── UDP ──>  Home Assistant (this integration)
```

- The **ekontrol** module is the bus master: about once a minute it reads all values from the controller.
- The converter taps the bus and forwards everything it hears to Home Assistant over UDP. Only in a
  polling mode does the integration also send requests the other way.
- By default the integration **only listens**. It never sends anything to the bus, so it cannot disturb
  ekontrol or the heat pump. Values update as soon as ekontrol reads them (most values about once a
  minute).
- Optionally the integration can also ask the controller for data itself: next to ekontrol, or without
  ekontrol (**not tested on a real device yet**). See [Modes](#modes).

## Requirements

- Home Assistant 2026.3 or newer, with the **Marketplace** (built in since Home Assistant 2026.11) or
  [HACS](https://hacs.xyz/) on older versions.
- An RS485-to-Ethernet converter on the controller's RS485 bus, next to ekontrol. Tested with
  **Waveshare RS485 TO ETH (B)**.
- A working **ekontrol** module. Without it nobody asks the controller for data, so there is nothing
  to listen to, unless you choose the mode without ekontrol (**not tested on a real device yet**).

## Converter settings

Settings of a working installation with **Waveshare RS485 TO ETH (B)** (firmware V1.452). Most of them
are on the converter's web page; the framing rule and a few options only in the Vircom tool.

**Required**

| Setting | Value |
|---|---|
| Work Mode | UDP |
| Destination IP (Vircom: Dest. IP) | the IP address of your Home Assistant |
| Destination Port (Vircom: Dest. Port) | 4196, or the port you set in the integration |
| Baud Rate, Databits, Parity, Stopbits | 38400, 8, None, 1 (8N1) |
| Flow control | None |
| Protocol (web: Multi-Host Settings; Vircom: Transfer Protocol) | None: bytes are passed unchanged, no Modbus conversion |
| Device Port | 4196; only for the polling modes: the integration sends its requests to this port |

**Framing rule** (Vircom → Framing Rule): when the converter closes a UDP datagram.

| Setting | Value | Why |
|---|---|---|
| Max Interval | 3 ms | a datagram goes out after 3 ms of silence on the bus, so each frame usually gets its own datagram; shorter is better |
| Max Frame Length | 1300 bytes | more than any frame (the longest is 80 bytes) |

The integration also copes with frames glued together or split between datagrams.

**Multi-host** (web: Multi-Host Settings; Vircom: More Advanced Settings → RS485 Multi-Host Support
Settings). These only matter when something *transmits* through the converter: the integration in one
of its polling modes, or for example a Node-RED flow that polls the controller. In the default listen-only
mode the integration never transmits, so they do not affect it.

| Setting | Value |
|---|---|
| Enable Multi-host | Yes |
| Instruction Time out (Vircom: maximum wait time of RS485 query command) | 224 ms (a multiple of 32) |
| RS485 Conflict Time Gap (Vircom: RS485 bus conflict detection) | on, 20 ms: send only after the bus has been idle for 20 ms |

Even with conflict detection, a second device that transmits collides with ekontrol, because ekontrol
does not wait for a free bus. We measured about 800 repeated ekontrol requests per hour while Node-RED was
polling the controller, and none without it. The integration's diagnostics show this as
`repeated_requests`. The integration's polling mode next to ekontrol sends only in ekontrol's quiet
moments: no collisions, and about 230 repeated ekontrol requests per hour at a 20 s interval (see
[Modes](#modes)).

With Multi-host on, the controller answered about one in 180 of the integration's requests twice,
probably because the converter sent the request again. This does no harm: the extra answer carries the
same data. Whether Multi-host can be turned off when the integration is the only device that sends has
not been tested yet.

**Other settings of the tested installation:** IP mode Static (a fixed converter address, useful for
the integration's IP filter), Dest. Mode Dynamic (Vircom), No-Data-Restart Disable, Keep Alive Time 60 s.

## Installation

1. Click the **Open in Marketplace** button above, or add `https://github.com/ratajczykmarcin/ha-hewalex`
   as a custom repository of type **Integration** in the Marketplace (HACS).
2. Open **Hewalex (custom integration)** in the Marketplace and click **Download**.
3. Restart Home Assistant.

## Versions and updates

Each version is a GitHub release (`vX.Y.Z`, see the [changelog](CHANGELOG.md)). The Marketplace checks
for new releases by itself: a new version shows up in **Settings → Updates** and can be installed from
there (then restart Home Assistant). To check right away, open the integration in the Marketplace and
refresh its information from the ⋮ menu. Until the stable version 1.0.0 entities may still be renamed.
Beta versions (`X.Y.ZbN`) are marked as pre-releases and only reach installations
where the repository's pre-release switch is turned on.

## Configuration

[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=hewalex)

1. Click the button above, or go to **Settings → Devices & services → Add integration** and choose
   **Hewalex (custom integration)**.
2. Enter the **UDP port** (4196 by default), optionally the **converter IP address** to accept data
   only from it, and choose the **mode** (see [Modes](#modes); listen only by default).
3. In the polling modes, enter the converter's **IP address and port** (its Device Port, 4196 by
   default): the integration sends its requests there.
4. The integration listens for up to 90 s until the controller's serial number shows up on the bus,
   then creates the device. In the mode without ekontrol it first listens for 10 s whether ekontrol is
   there after all (if so, it sends nothing and asks you to choose another mode), then asks the
   controller for the serial number itself. If nothing usable arrives, the form says what it saw:
   - *Nothing arrived*: check the converter's destination IP and port, and any firewall.
   - *Data came from a different address*: check the converter IP you entered.
   - *No Hewalex frames*: check the converter's serial settings and Protocol None.
   - *No answer with the serial number*: check that ekontrol is connected and working.
   - *ekontrol is on the bus* (mode without ekontrol): nothing was sent; choose another mode.
   - *The controller did not answer* (mode without ekontrol): check the converter's IP address and
     port, its destination IP and port, and its serial settings.

The UDP port must not be used by anything else on the Home Assistant host (for example a Node-RED
flow that already listens on the same port).

**Options:** the number of minutes without data after which the entities become unavailable
(5 by default), the mode and the polling settings: converter IP address and port, interval (20 s) and
the integration's own bus address (physical 5, logical 4; 1 is ekontrol and 4 the controller).

### Modes

| Mode | What the integration does |
|---|---|
| **Listen only** (default) | Only listens; ekontrol polls the controller. Nothing is sent to the bus. |
| **Polling next to ekontrol** | Also reads all values itself, only in the quiet moments between ekontrol's requests, and spread between ekontrol's own full reads (about once a minute), so the data is never older than the interval. Tested on the real bus. |
| **Without ekontrol** (**not tested on a real device yet**) | Only the converter is connected to the controller: the integration is the only device asking for data and reads all values every interval. If ekontrol is heard after all, the integration keeps to its quiet moments and writes a warning to the log. |

In both polling modes turn off every other system that polls the controller (for example a Node-RED
flow): two systems asking at once collide. Next to ekontrol, ekontrol reacts to another device on the bus
by repeating its next request, about twice per read of the integration. This shows in the diagnostics as
`repeated_requests` and is not a collision as long as `unanswered_requests` stays at 0.

## Entities

Every one of the 354 known controller registers is available, with English and Polish names. About
60 entities are enabled by default (the values most people use); the rest are created disabled and can
be enabled in Home Assistant (entity settings → Enabled).

**Enabled by default:** temperatures T1–T14, outdoor unit values (air inlet Ta, evaporator, discharge
and suction temperatures, expansion valve, current, voltage, compressor frequency, pressures,
defrosting), compressor and condenser pump gear, controller and operating state, set temperatures and
the main hot water and heating settings, PV cooperation, heat storage, guest mode, pumps, valve and
heaters, high tariff, the heat storage program, a summary **Alarm**, the **controller time** (date
and time to the minute, e.g. "2026-12-13 10:15"), and a
diagnostic **Connection**. The device page shows the software and hardware versions like the ekontrol
portal does (for example "2u").

**Disabled by default:** all other settings, sensor statuses, every single alarm and protection bit,
the other hourly programs, the second outdoor unit and unknown registers.

Good to know:

- **Settings are read-only for now** (shown as diagnostic sensors). Changing them is planned later.
- **Room inputs T12 and T13** can be wired to a thermostat. The integration reads the controller's
  setting (room measurement of circuit 1 and 2): in thermostat mode the temperature entity becomes
  unavailable and a *Room thermostat* sensor shows the heating demand instead.
- **Input T15** can be wired to a contact, for example a flow switch. Turn on *Input T15 is a contact*
  in the integration options to get a contact sensor instead of the T15 temperature.
- A temperature of −50.0 °C or 130.0 °C from the controller means an open or short circuit (no
  sensor) and is shown as unknown.
- **Hourly programs** (hot water, circuits 1–3, heat storage, silent mode, heat pump) are *on* when the
  program is active now, by the controller's clock. Their attributes list the active hours for
  Monday–Friday, Saturday and Sunday.
- **Alarm** is on when any alarm bit is set; its `active` attribute lists them.
- Sensors with named states (for example the installation configuration) also have a `value`
  attribute with the number behind the state.
- **Last data** shows when controller data last arrived, also during an outage.

## Diagnostics

**Settings → Devices & services → Hewalex → ⋮ → Download diagnostics** gives the bus statistics and
all decoded values (the serial number is removed). Counters worth checking:

- `repeated_requests`: ekontrol repeating its requests. In the listen-only mode it should be 0; higher
  values usually mean another device is transmitting on the bus at the same time (collisions). In the
  polling mode next to ekontrol about two per read of the integration are normal (see [Modes](#modes)).
- `unanswered_requests`: requests without an answer. It should stay at 0.
- `responses_by_dst`: who received the controller's answers. Address 1 is ekontrol and 5 the
  integration in a polling mode; any other address means another master is polling the controller.
- `polling`: in the polling modes, the integration's own requests, answers, timeouts and the mode.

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
> właściciela i służą tu wyłącznie do wskazania urządzeń, z którymi integracja współpracuje. Używasz jej
> na własne ryzyko.

Integracja dla **pomp ciepła Hewalex PCCO ze sterownikiem G-426**. Odczytuje dane pompy z magistrali
RS485 przez konwerter RS485-Ethernet i pokazuje je w Home Assistant.

> **Wersja beta 1.0.** Dostępne są wszystkie znane wartości. Tylko odczyt: nie zmienia jeszcze ustawień.

**Jak to działa.** Masterem magistrali jest moduł **ekontrol**: mniej więcej raz na minutę odczytuje
wszystkie wartości ze sterownika. Konwerter przesyła do Home Assistanta przez UDP wszystko, co słyszy na
magistrali; tylko w trybie z odpytywaniem integracja wysyła też zapytania w drugą stronę. Domyślnie integracja **tylko słucha** i nic nie wysyła, więc nie zakłóca pracy ekontrol ani
pompy. Opcjonalnie może też sama pytać sterownik o dane: przy ekontrol albo bez ekontrol (**jeszcze nie
testowane na prawdziwym urządzeniu**), zob. [Tryby pracy](#tryby-pracy). Bez działającego ekontrol i bez
trybu „bez ekontrol” nie ma czego słuchać.

**Wymagania:** Home Assistant 2026.3 lub nowszy z **Marketplace** (wbudowany od Home Assistant 2026.11)
albo z HACS w starszych wersjach, konwerter RS485-Ethernet (sprawdzony: Waveshare RS485 TO ETH (B))
i działający moduł ekontrol (chyba że wybierzesz tryb bez ekontrol, **jeszcze nie testowany na prawdziwym
urządzeniu**).

### Ustawienia konwertera

Ustawienia działającej instalacji z **Waveshare RS485 TO ETH (B)** (firmware V1.452). Większość jest na
stronie WWW konwertera; reguła ramkowania i kilka opcji tylko w programie Vircom.

**Wymagane**

| Ustawienie | Wartość |
|---|---|
| Work Mode | UDP |
| Destination IP (Vircom: Dest. IP) | adres IP Home Assistanta |
| Destination Port (Vircom: Dest. Port) | 4196 albo port ustawiony w integracji |
| Baud Rate, Databits, Parity, Stopbits | 38400, 8, None, 1 (8N1) |
| Flow control | None |
| Protocol (WWW: Multi-Host Settings; Vircom: Transfer Protocol) | None: bajty bez zmian, bez konwersji Modbus |
| Device Port | 4196; tylko dla trybów z odpytywaniem: na ten port integracja wysyła zapytania |

**Reguła ramkowania** (Vircom → Framing Rule), czyli kiedy konwerter zamyka datagram UDP:

| Ustawienie | Wartość | Dlaczego |
|---|---|---|
| Max Interval | 3 ms | datagram wychodzi po 3 ms ciszy na magistrali, więc zwykle każda ramka ma własny datagram; im krócej, tym lepiej |
| Max Frame Length | 1300 bajtów | więcej niż jakakolwiek ramka (najdłuższa ma 80 bajtów) |

Integracja radzi sobie też z ramkami sklejonymi albo podzielonymi między datagramy.

**Multi-host** (WWW: Multi-Host Settings; Vircom: More Advanced Settings → RS485 Multi-Host Support
Settings). Te ustawienia mają znaczenie tylko wtedy, gdy coś *nadaje* przez konwerter: integracja w
jednym z trybów z odpytywaniem albo np. przepływ Node-RED odpytujący sterownik. W domyślnym trybie
„tylko nasłuch” integracja nigdy nie nadaje, więc jej nie dotyczą.

| Ustawienie | Wartość |
|---|---|
| Enable Multi-host | Yes |
| Instruction Time out (Vircom: maximum wait time of RS485 query command) | 224 ms (wielokrotność 32) |
| RS485 Conflict Time Gap (Vircom: RS485 bus conflict detection) | włączone, 20 ms: nadawanie dopiero po 20 ms ciszy na magistrali |

Nawet z wykrywaniem konfliktów drugie urządzenie, które nadaje, koliduje z ekontrol, bo ekontrol nie czeka
na wolną magistralę. Zmierzyliśmy ok. 800 powtórzonych zapytań ekontrol na godzinę, gdy Node-RED odpytywał
sterownik, i zero bez niego. W diagnostyce integracji widać to jako `repeated_requests`. Integracja w trybie
odpytywania przy ekontrol nadaje tylko w chwilach ciszy ekontrol: bez kolizji, a ekontrol powtarza ok. 230
zapytań na godzinę przy interwale 20 s (zob. [Tryby pracy](#tryby-pracy)).

Przy włączonym Multi-host sterownik odpowiedział dwa razy na mniej więcej jedno na 180 zapytań integracji,
prawdopodobnie dlatego, że konwerter wysłał zapytanie ponownie. Nie szkodzi to: dodatkowa odpowiedź niesie
te same dane. Czy Multi-host można wyłączyć, gdy nadaje tylko integracja, nie było jeszcze sprawdzane.

**Pozostałe ustawienia sprawdzonej instalacji:** IP mode Static (stały adres konwertera, przydatny do
filtra IP w integracji), Dest. Mode Dynamic (Vircom), No-Data-Restart Disable, Keep Alive Time 60 s.

### Instalacja

1. Kliknij przycisk **Open in Marketplace** na górze strony albo dodaj w Marketplace (HACS)
   `https://github.com/ratajczykmarcin/ha-hewalex` jako własne repozytorium typu **Integration**.
2. Otwórz **Hewalex (custom integration)** w Marketplace i kliknij **Download**.
3. Uruchom ponownie Home Assistanta.

**Wersje i aktualizacje:** każda wersja to wydanie na GitHubie (`vX.Y.Z`, zmiany w
[CHANGELOG.md](CHANGELOG.md)). Wersje beta (`X.Y.ZbN`) są oznaczone jako pre-release i trafiają tylko tam,
gdzie przy repozytorium Hewalex włączono przełącznik pre-release. Marketplace sam sprawdza nowe wydania:
nowa wersja pojawi się w **Ustawienia → Aktualizacje** i można ją stamtąd zainstalować (potem restart Home Assistanta). Żeby
sprawdzić od razu, otwórz integrację w Marketplace i odśwież informacje z menu ⋮. Do stabilnej wersji 1.0.0
nazwy encji mogą się jeszcze zmienić.

### Konfiguracja

1. Kliknij przycisk **Add integration** w sekcji Configuration albo wybierz **Ustawienia → Urządzenia
   oraz usługi → Dodaj integrację → Hewalex (custom integration)**.
2. Podaj **port UDP** (domyślnie 4196), opcjonalnie **adres IP konwertera** i wybierz **tryb pracy**
   (zob. [Tryby pracy](#tryby-pracy); domyślnie tylko nasłuch).
3. W trybach z odpytywaniem podaj **adres IP i port konwertera** (jego Device Port, domyślnie 4196):
   tam integracja wysyła zapytania.
4. Integracja słucha do 90 s, aż na magistrali pojawi się numer seryjny sterownika, i tworzy urządzenie.
   W trybie bez ekontrol najpierw przez 10 s sprawdza, czy ekontrol jednak jest (jeśli tak, nic nie wysyła
   i prosi o wybór innego trybu), a potem sama pyta sterownik o numer seryjny.
   Jeśli nic użytecznego nie przyjdzie, formularz pokaże, co było widać (brak danych, inny nadawca,
   brak ramek Hewalex, brak odpowiedzi z numerem seryjnym, a w trybie bez ekontrol: ekontrol na
   magistrali albo brak odpowiedzi sterownika).

Port UDP nie może być zajęty przez nic innego na hoście Home Assistanta (np. przepływ Node-RED, który
już słucha na tym samym porcie). W opcjach ustawisz, po ilu minutach bez danych encje stają się
niedostępne (domyślnie 5), tryb pracy i ustawienia odpytywania: adres IP i port konwertera, interwał
(20 s) i własny adres integracji na magistrali (fizyczny 5, logiczny 4; 1 to ekontrol, 4 sterownik).

### Tryby pracy

| Tryb | Co robi integracja |
|---|---|
| **Tylko nasłuch** (domyślny) | Tylko słucha; sterownik odpytuje ekontrol. Nic nie jest wysyłane na magistralę. |
| **Odpytywanie przy ekontrol** | Dodatkowo sama odczytuje wszystkie wartości, wyłącznie w chwilach ciszy między zapytaniami ekontrol i pomiędzy jego własnymi pełnymi odczytami (mniej więcej raz na minutę), tak żeby dane nie były starsze niż interwał. Sprawdzone na prawdziwej magistrali. |
| **Bez ekontrol** (**jeszcze nie testowane na prawdziwym urządzeniu**) | Do sterownika jest podłączony tylko konwerter: integracja jako jedyna pyta o dane i odczytuje wszystko co interwał. Jeśli jednak usłyszy ekontrol, trzyma się jego chwil ciszy i zapisuje ostrzeżenie w logu. |

W obu trybach z odpytywaniem wyłącz odpytywanie w innych systemach (np. w przepływie Node-RED): dwa
systemy pytające naraz kolidują. Przy ekontrol moduł reaguje na drugie urządzenie na magistrali,
powtarzając swoje najbliższe zapytanie, mniej więcej dwa razy na każdy odczyt integracji. W diagnostyce
widać to jako `repeated_requests` i nie jest to kolizja, dopóki `unanswered_requests` wynosi 0.

### Encje

Dostępny jest każdy z 354 znanych rejestrów sterownika, z nazwami po polsku i angielsku. Około 60 encji
jest domyślnie włączonych (najczęściej używane wartości); pozostałe są utworzone jako wyłączone i można je
włączyć w Home Assistant (ustawienia encji → Włączona).

- **Domyślnie włączone:** temperatury T1–T14, wartości jednostki zewnętrznej, bieg sprężarki i pompy
  skraplacza, stan sterownika i stan pracy, temperatury zadane i główne ustawienia CWU i CO, współpraca z PV,
  magazyn ciepła, tryb gości, pompy, zawór i grzałki, wysoka taryfa, program magazynu ciepła, zbiorczy
  **Alarm**, **czas sterownika** (data i godzina co do minuty, np. „2026-12-13 10:15”) i diagnostyczne
  **Połączenie**. Strona urządzenia pokazuje wersje
  oprogramowania i sprzętu tak jak portal ekontrol (np. „2u”).
- **Ustawienia są na razie tylko do odczytu** (sensory diagnostyczne).
- **Wejścia T12 i T13** mogą być termostatami. Integracja odczytuje ustawienie sterownika (pomiar
  temperatury pokojowej CO1 i CO2): w trybie termostatu temperatura jest niedostępna, a czujnik *Termostat
  pokojowy* pokazuje żądanie grzania.
- **Wejście T15** może być stykiem, np. czujnikiem przepływu: włącz w opcjach integracji *Wejście T15 to
  styk*, a zamiast temperatury T15 pojawi się czujnik styku.
- −50,0 °C albo 130,0 °C ze sterownika to rozwarcie albo zwarcie (brak czujnika), pokazywane jako nieznane.
- **Programy godzinowe** są *włączone*, gdy program jest aktywny teraz (według zegara sterownika); atrybuty
  podają aktywne godziny dla Pn–Pt, soboty i niedzieli.
- **Alarm** jest włączony, gdy ustawiony jest jakikolwiek bit alarmu; atrybut `active` je wymienia.
- Sensory z nazwanymi stanami (np. konfiguracja instalacji) mają też atrybut `value` z liczbą.
- **Ostatnie dane** pokazują, kiedy ostatnio przyszły dane sterownika, także podczas przerwy.

**Diagnostyka:** **Ustawienia → Urządzenia oraz usługi → Hewalex → ⋮ → Pobierz diagnostykę** (bez numeru
seryjnego). W trybie „tylko nasłuch” `repeated_requests` powinno być 0; większa wartość zwykle oznacza,
że na magistrali nadaje jeszcze inne urządzenie (kolizje). W trybie odpytywania przy ekontrol mniej więcej
dwa powtórzenia na każdy odczyt integracji są normalne (zob. [Tryby pracy](#tryby-pracy)).
`unanswered_requests` powinno zostać 0. Sekcja `polling` pokazuje tryb oraz zapytania, odpowiedzi
i timeouty samej integracji.
