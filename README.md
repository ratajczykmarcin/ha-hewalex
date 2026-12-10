# Hewalex heat pump for Home Assistant

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ratajczykmarcin&repository=ha-hewalex&category=integration)

Custom integration for **Hewalex PCCO heat pumps with the G-426 controller**. It reads the heat pump's
data from the RS485 bus through an RS485-to-Ethernet converter and shows it in Home Assistant.

**[Polski opis niżej](#polski)**

> **Status: early development (0.1.x).** Only a few basic sensors are exposed now; the full set of
> values (all temperatures, states, alarms, schedules) is coming. Read-only: no settings can be changed.

## How it works

```
G-426 controller  <── RS485 ──>  ekontrol module  (polls the controller, talks to Hewalex servers)
                        │
                 RS485-to-Ethernet converter  ── UDP ──>  Home Assistant (this integration)
```

- The **ekontrol** module is the bus master: about once a minute it reads all values from the controller.
- The converter only taps the bus and forwards everything it hears to Home Assistant over UDP.
- The integration **only listens**. It never sends anything to the bus, so it cannot disturb ekontrol
  or the heat pump. Values update as soon as ekontrol reads them (most values about once a minute).

## Requirements

- Home Assistant 2026.3 or newer, with [HACS](https://hacs.xyz/).
- An RS485-to-Ethernet converter on the bus between the controller and ekontrol. Tested with
  **Waveshare RS485 TO ETH (B)**.
- A working **ekontrol** module. Without it nobody asks the controller for data, so there is nothing
  to listen to.

## Converter settings

Tested settings for Waveshare RS485 TO ETH (B), set in its web page or the Vircom tool:

| Setting | Value |
|---|---|
| Work mode | UDP |
| Serial port | 38400 baud, 8 data bits, no parity, 1 stop bit (8N1), no flow control |
| Destination IP | the IP address of your Home Assistant |
| Destination port | 4196 (or the port you set in the integration) |

## Installation

1. Click the **Open in HACS** button above, or in HACS open the menu ⋮ → **Custom repositories**,
   add `https://github.com/ratajczykmarcin/ha-hewalex` with type **Integration**.
2. Open **Hewalex** in HACS and click **Download**.
3. Restart Home Assistant.

## Versions and updates

Each version is a GitHub release (`vX.Y.Z`, see the [changelog](CHANGELOG.md)). HACS checks for new
releases by itself: a new version shows up in **Settings → Updates** and can be installed from there
(then restart Home Assistant). To check right away: HACS → **Hewalex** → ⋮ → **Update information**.
Until version 1.0 the integration is in testing and entities may still be renamed.

## Configuration

[![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=hewalex)

1. Click the button above, or go to **Settings → Devices & services → Add integration** and choose
   **Hewalex**.
2. Enter the **UDP port** (4196 by default) and, optionally, the **converter IP address** to accept
   data only from it.
3. The integration listens for up to 90 s until the controller's serial number shows up on the bus,
   then creates the device. If nothing usable arrives, the form says what it saw:
   - *Nothing arrived*: check the converter's destination IP and port, and any firewall.
   - *Data came from a different address*: check the converter IP you entered.
   - *No Hewalex frames*: check the converter's serial settings.
   - *No answer with the serial number*: check that ekontrol is connected and working.

The UDP port must not be used by anything else on the Home Assistant host (for example a Node-RED
flow that already listens on the same port).

**Options:** the number of minutes without data after which the entities become unavailable
(5 by default).

## Entities

| Entity | Register |
|---|---|
| Hot water temperature (T1) | 130 |
| Buffer temperature (T2) | 132 |
| Outdoor temperature (T14) | 156 |
| Air inlet temperature (Ta) | 300 |
| Compressor gear | 200 |
| Compressor frequency | 322 |
| Compressor current | 318 |
| Supply voltage | 320 |
| Connection (diagnostic) | on while data arrives |

A temperature of −50.0 °C from the controller means "no sensor" and is shown as unknown.

## Diagnostics

**Settings → Devices & services → Hewalex → ⋮ → Download diagnostics** gives the bus statistics and
all decoded values (the serial number is removed). Counters worth checking:

- `repeated_requests`: ekontrol repeating its requests. It should be 0. Higher values usually mean
  another device is transmitting on the bus at the same time (collisions).
- `responses_by_dst`: who received the controller's answers. Address 1 is ekontrol; any other address
  means another master is polling the controller.

## Development

- Python 3.14, `pip install -r requirements_dev.txt`, then `pytest` and `ruff check .`.
- The tests run Home Assistant's test harness and work on Windows too (see `tests/conftest.py`).
- `tools/` has helpers that only listen: `capture.py` (record traffic), `analyze.py` (summarize a
  recording), `listen.py` (live view of value changes), `replay.py` (replay a recording to a local
  port; it refuses non-local targets so it never feeds a converter).
- Releases: add changes under `[Unreleased]` in `CHANGELOG.md`, run `tools/release.py X.Y.Z` (bumps
  `manifest.json` and the changelog), commit, tag `vX.Y.Z`, push, then create the GitHub release from
  the tag with the text from `tools/release.py --notes X.Y.Z`.

## License

[MIT](LICENSE)

---

## Polski

Integracja dla **pomp ciepła Hewalex PCCO ze sterownikiem G-426**. Odczytuje dane pompy z magistrali
RS485 przez konwerter RS485-Ethernet i pokazuje je w Home Assistant.

> **Wczesna wersja (0.1.x).** Na razie tylko kilka podstawowych sensorów; pełny zestaw wartości
> (temperatury, stany, alarmy, harmonogramy) będzie później. Tylko odczyt: nie zmienia ustawień.

**Jak to działa.** Masterem magistrali jest moduł **ekontrol**: mniej więcej raz na minutę odczytuje
wszystkie wartości ze sterownika. Konwerter przesyła do Home Assistanta przez UDP wszystko, co słyszy na
magistrali. Integracja **tylko słucha** i nigdy nic nie wysyła, więc nie zakłóca pracy ekontrol ani pompy.
Bez działającego ekontrol nie ma czego słuchać.

**Wymagania:** Home Assistant 2026.3 lub nowszy z HACS, konwerter RS485-Ethernet (sprawdzony:
Waveshare RS485 TO ETH (B)) i działający moduł ekontrol.

**Ustawienia konwertera:** tryb UDP; port szeregowy 38400, 8N1, bez kontroli przepływu; docelowy adres IP
to adres Home Assistanta; docelowy port 4196 (albo ten ustawiony w integracji).

**Instalacja:**

1. Kliknij przycisk **Open in HACS** na górze strony albo w HACS wybierz menu ⋮ → **Custom repositories**
   i dodaj `https://github.com/ratajczykmarcin/ha-hewalex` jako **Integration**.
2. Otwórz **Hewalex** w HACS i kliknij **Download**.
3. Uruchom ponownie Home Assistanta.

**Wersje i aktualizacje:** każda wersja to wydanie na GitHubie (`vX.Y.Z`, zmiany w
[CHANGELOG.md](CHANGELOG.md)). HACS sam sprawdza nowe wydania: nowa wersja pojawi się w **Ustawienia →
Aktualizacje** i można ją stamtąd zainstalować (potem restart Home Assistanta). Od razu: HACS → **Hewalex**
→ ⋮ → **Aktualizuj informacje**. Do wersji 1.0 integracja jest w fazie testów i nazwy encji mogą się zmienić.

**Konfiguracja:**

1. Kliknij przycisk **Add integration** w sekcji Configuration albo wybierz **Ustawienia → Urządzenia
   oraz usługi → Dodaj integrację → Hewalex**.
2. Podaj **port UDP** (domyślnie 4196) i opcjonalnie **adres IP konwertera**.
3. Integracja słucha do 90 s, aż na magistrali pojawi się numer seryjny sterownika, i tworzy urządzenie.
   Jeśli nic użytecznego nie przyjdzie, formularz pokaże, co było widać (brak danych, inny nadawca,
   brak ramek Hewalex, brak odpowiedzi z numerem seryjnym).

Port UDP nie może być zajęty przez nic innego na hoście Home Assistanta (np. przepływ Node-RED, który
już słucha na tym samym porcie). W opcjach ustawisz, po ilu minutach bez danych encje stają się
niedostępne (domyślnie 5).

**Diagnostyka:** **Ustawienia → Urządzenia oraz usługi → Hewalex → ⋮ → Pobierz diagnostykę** (bez numeru
seryjnego). `repeated_requests` powinno być 0; większa wartość zwykle oznacza, że na magistrali nadaje
jeszcze inne urządzenie (kolizje).
