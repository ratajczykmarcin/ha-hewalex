# Changelog

All notable changes to this integration are listed here. Versions follow
[Semantic Versioning](https://semver.org/); the format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [2.0.0] - 2026-12-26

### Added

- Writing settings, off by default: turn on *Write settings* in the integration options. It needs the
  converter IP address and port for requests, also in the listen-only mode. The settings listed in
  the README then become input boxes and switches in the device's Controls group, instead of their
  sensors: hot water (comfort and eco temperature, hysteresis, heating, guest mode), circuit 1
  (on, heating curve and its correction, minimum and maximum supply temperature, room temperature
  comfort and eco), heating hysteresis, heat storage (program for every day, water temperature,
  maximum compressor gear for PV), the hot water and heating heaters with their bivalent
  temperatures, and *Heat pump enabled*. The ranges are those of the panel.
- Writes go in the quiet moments between ekontrol's requests, at least 1 s apart, and are checked by
  reading the value back: the entity shows the value the controller confirmed, and a failed write
  says why. Quick changes are written one after the other; a change replaced while waiting is
  skipped. A change made on the panel or in the ekontrol portal shows up in the entity too. Tested
  on the real bus next to ekontrol.
- *Hot water program mode*, *Circuit 1 program mode* and *Circuit 2 program mode*: inactive, eco or
  comfort now, like in the ekontrol portal.
- Diagnostics: counters of the writes.

### Changed

- The sensors of the settings that can be written are enabled by default, so the values can be
  watched also with writing off.
- The `min` and `max` attributes of these settings show the panel's ranges (e.g. 10–65 °C for hot
  water instead of 75).
- Registers 1378 and 1414 are called "Bivalent temperature, hot water / heating (heater below it)",
  as in the ekontrol portal.

### Fixed

- *Compressor control range for heating (auto)* is in °C with one decimal: it showed 50 where the
  ekontrol portal shows 5.

## [1.0.0] - 2026-12-21

### Added

- Serial number sensor (diagnostic) and "Last data": when controller data last arrived, to the minute.
- Mixing valve configuration shown as none, heating circuit or heating installation.
- Enum sensors have a `value` attribute with the number behind the state.
- The expansion valve opening is shown in steps.
- Mode setting, during setup and in the options. The default is still listen only.
  - **Polling next to ekontrol**: the integration also reads all values itself, only in the quiet
    moments between ekontrol's requests and spread between ekontrol's own full reads. Tested on the
    real bus.
  - **Without ekontrol** (**not tested on a real device yet**): the integration is the only device
    asking the controller for data; during setup it asks for the serial number itself, and sends
    nothing if ekontrol is heard.
- Polling settings: converter IP address and port, interval, the integration's own bus address.
- Diagnostics: the mode and the integration's own requests, answers and timeouts.
- Attributes on every entity read from the controller: `value` (the number behind the state), `adr`
  (register address), `name` (register name), `action` (`r` or `r/w`), `b` (bytes), `multiplier`,
  `unit`; settings also `min`, `max` and `step` (ranges from the ekontrol portal); `form_array` for named
  states, `array_bits_text` for bit fields, `bit` for single bits. These fixed details are not stored in
  the history.
- The UDP port and the IP filter can be changed later in the options.
- Attribute `raw_value`: the value read directly from the register, before scaling.

### Changed

- Controller time is shown as date and time to the minute (for example "2026-12-13 10:15") instead of
  "41 seconds ago", and changes at most once a minute. It is now a regular sensor, not a diagnostic one.
- Sensor T7 is called "Heating return temperature (T7)", as on the controller and in the ekontrol
  portal, instead of the register name "hot water inlet to condenser".
- Numbers in the setup and options forms (port, minutes, interval, addresses) are typed into boxes
  instead of sliders, and no field carries the "required" asterisk any more: every field has a default.
- The mode description in the options is shorter.
- Input T15 is a contact (flow switch S15) by default in new installations. Existing installations
  keep their setting; it can be changed in the options.
- The contact on input T15 is called "Flow switch S15" ("Czujnik przepływu S15").
- Temperatures of −50.0 °C and 130.0 °C (open or short circuit) are shown as the controller gives
  them instead of "unknown"; the *Sensor T1–T16 status* entities say whether a measurement is correct.
- Room inputs T12 and T13 used as thermostats keep showing their temperature as the controller gives
  it, next to the *Room thermostat* sensors (it was unavailable before).
- The polling interval is at least 20 s; its description says shortly that it is the longest time
  between two full reads.
- Clearer names of the port and address fields in the setup and the options: "UDP port for incoming
  data", "Sender IP address", "Converter IP address for requests" and "Converter port for requests",
  each saying which converter setting it matches. The README lists every field.
- "Last data" shows the time to the second, e.g. "2026-12-15 10:15:42". With ekontrol its state
  changes about every 3 s.
- When adding the integration, the converter IP address and port for requests are in the first form,
  below the mode; before, they were in a second step that was easy to miss.
- The required room temperature of circuit 1 (comfort and eco) is enabled by default, also in existing
  installations (unless you disabled it yourself).
- When adding the integration, the polling interval and the integration's physical and logical
  address are in the first form too, below the converter fields; before, they could be changed only
  later in the options.

### Fixed

- Entities enabled by default are enabled also when a removed device is added again. Home Assistant
  remembers removed entities and brought them back disabled; now the integration enables them and
  Home Assistant adds them about 30 seconds later. Entities you disabled yourself stay disabled.

## [0.2.1] - 2026-12-13

### Changed

- Software and hardware versions are shown like in the ekontrol portal (for example "2u" and "3a"
  instead of 29954 and 24835), on the device page and in their entities.
- The controller time is enabled by default, also in existing installations (unless you disabled it
  yourself).

## [0.2.0] - 2026-12-12

### Added

- All 354 known controller registers as entities, with English and Polish names: numeric and enum
  sensors, binary sensors for flags and every alarm, protection, output and state bit. About 60 are
  enabled by default, the rest can be enabled in Home Assistant.
- Operating state (ready, heating, hot water heating, heat pump off), a summary Alarm, the controller
  time, and hourly programs that are on while the program is active by the controller's clock.
- Room thermostats on inputs T12 and T13, detected from the controller's room measurement setting.
- Option: input T15 is a contact (for example a flow switch S15).

### Fixed

- Reloading the integration (for example after changing options) could fail with "address in use",
  because the old socket was not closed yet.
- The controller's weekday register counts from Monday (0), not from Sunday as the manufacturer's
  list says.

### Changed

- The integration is shown as "Hewalex (custom integration)". The domain stays `hewalex`, so existing
  installations keep working.
- README: notice that this is an unofficial project, not affiliated with Hewalex; installation through
  the Marketplace (HACS); full converter settings (framing rule, multi-host timing).
- Setup error "no Hewalex frames" also points to the converter's protocol setting.

## [0.1.0] - 2026-12-10

First test release.

### Added

- Passive UDP listener for the RS485 traffic between the G-426 controller and the ekontrol module.
  The integration never sends anything to the bus.
- Setup from the UI: UDP port, optional converter IP filter, waiting for the controller's serial
  number, and a clear message when no usable data arrives.
- Option: minutes without data before the entities become unavailable.
- Sensors: hot water (T1), buffer (T2), outdoor (T14) and air inlet (Ta) temperatures, compressor
  gear, frequency and current, supply voltage; a diagnostic connection sensor.
- Diagnostics download with bus statistics and all decoded values (without the serial number).
- English and Polish translations.
- Integration icon (Home Assistant 2026.3 or newer).

[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v2.0.0...HEAD
[2.0.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.1...v1.0.0
[0.2.1]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ratajczykmarcin/ha-hewalex/releases/tag/v0.1.0
