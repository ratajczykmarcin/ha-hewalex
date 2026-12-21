# Changelog

All notable changes to this integration are listed here. Versions follow
[Semantic Versioning](https://semver.org/); the format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.0.0b10] - 2026-12-21

### Changed

- When adding the integration, the polling interval and the integration's physical and logical
  address are in the first form too, below the converter fields; before, they could be changed only
  later in the options.

## [1.0.0b9] - 2026-12-21

### Fixed

- Entities enabled by default are enabled also when a removed device is added again. Home Assistant
  remembers removed entities and brought them back disabled; now the integration enables them and
  Home Assistant adds them about 30 seconds later. Entities you disabled yourself stay disabled.

## [1.0.0b8] - 2026-12-21

### Changed

- The required room temperature of circuit 1 (comfort and eco) is enabled by default, also in existing
  installations (unless you disabled it yourself).

## [1.0.0b7] - 2026-12-15

### Changed

- When adding the integration, the converter IP address and port for requests are in the first form,
  below the mode; before, they were in a second step that was easy to miss.

## [1.0.0b6] - 2026-12-15

### Changed

- "Last data" shows the time to the second, e.g. "2026-12-15 10:15:42". With ekontrol its state
  changes about every 3 s.

## [1.0.0b5] - 2026-12-14

### Added

- Attribute `raw_value`: the value read directly from the register, before scaling.

### Changed

- The polling interval is at least 20 s; its description says shortly that it is the longest time
  between two full reads.
- Clearer names of the port and address fields in the setup and the options: "UDP port for incoming
  data", "Sender IP address", "Converter IP address for requests" and "Converter port for requests",
  each saying which converter setting it matches. The README lists every field.

## [1.0.0b4] - 2026-12-14

### Added

- Attributes on every entity read from the controller: `value` (the number behind the state), `adr`
  (register address), `name` (register name), `action` (`r` or `r/w`), `b` (bytes), `multiplier`,
  `unit`; settings also `min`, `max` and `step` (ranges from the ekontrol portal); `form_array` for named
  states, `array_bits_text` for bit fields, `bit` for single bits. These fixed details are not stored in
  the history.
- The UDP port and the IP filter can be changed later in the options.

### Changed

- Input T15 is a contact (flow switch S15) by default in new installations. Existing installations
  keep their setting; it can be changed in the options.
- The contact on input T15 is called "Flow switch S15" ("Czujnik przepływu S15").
- Temperatures of −50.0 °C and 130.0 °C (open or short circuit) are shown as the controller gives
  them instead of "unknown"; the *Sensor T1–T16 status* entities say whether a measurement is correct.
- Room inputs T12 and T13 used as thermostats keep showing their temperature as the controller gives
  it, next to the *Room thermostat* sensors (it was unavailable before).

## [1.0.0b3] - 2026-12-13

### Changed

- Numbers in the setup and options forms (port, minutes, interval, addresses) are typed into boxes
  instead of sliders, and no field carries the "required" asterisk any more: every field has a default.
- The mode description in the options is shorter.

## [1.0.0b2] - 2026-12-13

### Added

- Mode setting, during setup and in the options. The default is still listen only.
  - **Polling next to ekontrol**: the integration also reads all values itself, only in the quiet
    moments between ekontrol's requests and spread between ekontrol's own full reads. Tested on the
    real bus.
  - **Without ekontrol** (**not tested on a real device yet**): the integration is the only device
    asking the controller for data; during setup it asks for the serial number itself, and sends
    nothing if ekontrol is heard.
- Polling settings: converter IP address and port, interval, the integration's own bus address.
- Diagnostics: the mode and the integration's own requests, answers and timeouts.

### Changed

- Sensor T7 is called "Heating return temperature (T7)", as on the controller and in the ekontrol
  portal, instead of the register name "hot water inlet to condenser".

## [1.0.0b1] - 2026-12-13

First beta of version 1.0.

### Added

- Serial number sensor (diagnostic) and "Last data": when controller data last arrived, to the minute.
- Mixing valve configuration shown as none, heating circuit or heating installation.
- Enum sensors have a `value` attribute with the number behind the state.
- The expansion valve opening is shown in steps.

### Changed

- Controller time is shown as date and time to the minute (for example "2026-12-13 10:15") instead of
  "41 seconds ago", and changes at most once a minute. It is now a regular sensor, not a diagnostic one.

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

[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b10...HEAD
[1.0.0b10]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b9...v1.0.0b10
[1.0.0b9]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b8...v1.0.0b9
[1.0.0b8]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b7...v1.0.0b8
[1.0.0b7]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b6...v1.0.0b7
[1.0.0b6]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b5...v1.0.0b6
[1.0.0b5]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b4...v1.0.0b5
[1.0.0b4]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b3...v1.0.0b4
[1.0.0b3]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b2...v1.0.0b3
[1.0.0b2]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b1...v1.0.0b2
[1.0.0b1]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.1...v1.0.0b1
[0.2.1]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ratajczykmarcin/ha-hewalex/releases/tag/v0.1.0
