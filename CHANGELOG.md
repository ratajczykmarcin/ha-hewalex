# Changelog

All notable changes to this integration are listed here. Versions follow
[Semantic Versioning](https://semver.org/); the format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.0.0b3] - 2026-12-13

### Changed

- Numbers in the setup and options forms (port, minutes, interval, addresses) are typed into boxes
  instead of sliders, and no field carries the "required" asterisk any more: every field has a default.
- The mode description in the options is shorter; the advice to turn off polling in other systems
  (for example Node-RED) stays in the README.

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

First beta of version 1.0: every entity of the old Node-RED and MQTT setup has a counterpart.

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

[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b3...HEAD
[1.0.0b3]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b2...v1.0.0b3
[1.0.0b2]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v1.0.0b1...v1.0.0b2
[1.0.0b1]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.1...v1.0.0b1
[0.2.1]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ratajczykmarcin/ha-hewalex/releases/tag/v0.1.0
