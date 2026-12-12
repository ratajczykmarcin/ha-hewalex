# Changelog

All notable changes to this integration are listed here. Versions follow
[Semantic Versioning](https://semver.org/); the format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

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

[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ratajczykmarcin/ha-hewalex/releases/tag/v0.1.0
