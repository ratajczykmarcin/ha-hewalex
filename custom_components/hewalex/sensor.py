"""Sensors: numeric and enum registers, operating state, controller clock.

Sensory: rejestry liczbowe i enum, stan pracy, zegar sterownika.

Which register becomes which entity, and its names, come from catalog.py.
Który rejestr staje się którą encją i jakie ma nazwy, określa catalog.py.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    DOMAIN as SENSOR_DOMAIN,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    REVOLUTIONS_PER_MINUTE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HewalexConfigEntry
from .catalog import (
    BITS,
    CLOCK_REGISTERS,
    NUMBER_SETTINGS,
    OPERATING_STATE_REGISTER,
    OPERATING_STATES,
    SCHEDULE_MODE_STATES,
    SCHEDULE_MODES,
    SCHEDULES,
    SENSOR,
    SPECS,
    STATE_SETS,
    T15_INPUT,
    Spec,
)
from .const import CONF_T15_CONTACT, CONF_WRITE_SETTINGS, DEFAULT_T15_CONTACT
from .coordinator import HewalexCoordinator
from .entity import REG_HOUR, REG_WEEKDAY, HewalexEntity, program_active
from .geco.registers import Register, format_version

# Register unit -> (device class, HA unit) / jednostka rejestru -> (klasa, jednostka HA)
UNITS: dict[str, tuple[SensorDeviceClass | None, str]] = {
    "°C": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
    "A": (SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE),
    "V": (SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT),
    "Hz": (SensorDeviceClass.FREQUENCY, UnitOfFrequency.HERTZ),
    "bar": (SensorDeviceClass.PRESSURE, UnitOfPressure.BAR),
    "s": (SensorDeviceClass.DURATION, UnitOfTime.SECONDS),
    "min": (SensorDeviceClass.DURATION, UnitOfTime.MINUTES),
    "rpm": (None, REVOLUTIONS_PER_MINUTE),
    "%": (None, PERCENTAGE),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    t15_contact = entry.options.get(CONF_T15_CONTACT, DEFAULT_T15_CONTACT)
    writing = entry.options.get(CONF_WRITE_SETTINGS, False)
    registers = coordinator.store.registers
    entities: list[SensorEntity] = [
        HewalexOperatingStateSensor(coordinator),
        HewalexClockSensor(coordinator),
        HewalexLastDataSensor(coordinator),
    ]
    for spec in SPECS.values():
        if spec.platform != SENSOR or (spec.address == T15_INPUT and t15_contact):
            continue
        if writing and spec.address in NUMBER_SETTINGS:
            continue  # one entity per setting: a number instead / jedna encja: number zamiast
        register = registers[spec.address]
        if spec.states:
            entities.append(HewalexEnumSensor(coordinator, spec, register))
        elif spec.version:
            entities.append(HewalexVersionSensor(coordinator, spec))
        else:
            entities.append(HewalexRegisterSensor(coordinator, spec, register))
    programs = {schedule.key: schedule.registers for schedule in SCHEDULES}
    entities.extend(
        HewalexScheduleModeSensor(coordinator, mode.key, programs[mode.on], programs[mode.comfort],
                                  enabled=mode.enabled)
        for mode in SCHEDULE_MODES
    )  # fmt: skip
    coordinator.add_entities(SENSOR_DOMAIN, entities)
    async_add_entities(entities)


def _diagnostic(spec: Spec, register: Register) -> bool:
    return register.writable if spec.diagnostic is None else spec.diagnostic


class HewalexRegisterSensor(HewalexEntity, SensorEntity):
    """Numeric register / rejestr liczbowy."""

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec, register: Register) -> None:
        self.address = spec.address
        diagnostic = _diagnostic(spec, register)
        super().__init__(
            coordinator, spec.key, watch={spec.address}, enabled=spec.enabled,
            diagnostic=diagnostic,
        )  # fmt: skip
        device_class, unit = UNITS.get(register.unit or "", (None, None))
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if not diagnostic:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_suggested_display_precision = 1 if register.scale < 1 else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address)

    @property
    def native_value(self) -> int | float | None:
        # -50.0 and 130.0 °C (open or short circuit) are shown as the controller gives them;
        # the "Sensor Tn status" entities tell why. Also T12/T13 used as thermostats: the room
        # thermostat sensors show the demand (user's decision 2026-12-14)
        # -50,0 i 130,0 °C (rozwarcie albo zwarcie) są pokazywane tak jak podaje sterownik;
        # dlaczego, mówią encje „Status czujnika Tn”. Także T12/T13 jako termostaty: żądanie
        # grzania pokazują czujniki termostatu pokojowego (decyzja użytkownika 2026-12-14)
        return self.store.value(self.address)


class HewalexEnumSensor(HewalexEntity, SensorEntity):
    """Register with named values / rejestr z nazwanymi wartościami."""

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec, register: Register) -> None:
        self.address = spec.address
        super().__init__(
            coordinator, spec.key, watch={spec.address}, enabled=spec.enabled,
            diagnostic=_diagnostic(spec, register),
        )  # fmt: skip
        assert spec.states is not None
        self._states = {raw: key for raw, (key, _en, _pl) in STATE_SETS[spec.states].items()}
        self._attr_options = list(self._states.values())

    @property
    def native_value(self) -> str | None:
        return self._states.get(self.store.raw(self.address))  # type: ignore[arg-type]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # "value" is the number behind the state, as the old "... - wartość" sensors showed it
        # „value” to liczba stojąca za stanem, jak w dawnych sensorach „... - wartość”
        return self.register_attributes(self.address)


class HewalexVersionSensor(HewalexEntity, SensorEntity):
    """Version shown like in the ekontrol portal, e.g. "2u" / wersja jak w portalu, np. „2u”."""

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec) -> None:
        self.address = spec.address
        super().__init__(
            coordinator, spec.key, watch={spec.address}, enabled=spec.enabled, diagnostic=True
        )

    @property
    def native_value(self) -> str | None:
        raw = self.store.raw(self.address)
        return None if raw is None else format_version(raw)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address)


class HewalexOperatingStateSensor(HewalexEntity, SensorEntity):
    """Main state from the algorithm bits p196 / główny stan z bitów algorytmu p196.

    Hot water heating wins over heating, then "heat pump off", otherwise "ready".
    Grzanie CWU ma pierwszeństwo przed CO, potem „pompa wyłączona”, w innym razie „gotowość”.
    """

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "operating_state", watch={OPERATING_STATE_REGISTER})
        self._attr_options = list(OPERATING_STATES)

    @property
    def native_value(self) -> str | None:
        raw = self.store.raw(OPERATING_STATE_REGISTER)
        if raw is None:
            return None
        for bit, state in ((1, "hot_water"), (0, "heating"), (4, "off")):
            if raw >> bit & 1:
                return state
        return "ready"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        raw = self.store.raw(OPERATING_STATE_REGISTER)
        bits = BITS[OPERATING_STATE_REGISTER].bits
        flags = [bit.en for number, bit in enumerate(bits) if (raw or 0) >> number & 1]
        return {"flags": flags, **self.register_attributes(OPERATING_STATE_REGISTER)}


class HewalexClockSensor(HewalexEntity, SensorEntity):
    """Controller date and time as text, to the minute, e.g. "2026-12-13 10:15".

    Data i czas sterownika jako tekst, co do minuty, np. „2026-12-13 10:15”.

    Text instead of a timestamp, because Home Assistant lists timestamps as "41 seconds ago".
    Seconds are not watched, so the state changes at most once a minute.
    Tekst zamiast znacznika czasu, bo Home Assistant pokazuje znaczniki jako „41 sekund temu”.
    Sekundy nie są obserwowane, więc stan zmienia się najwyżej raz na minutę.
    """

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "controller_clock", watch=CLOCK_REGISTERS)

    @property
    def native_value(self) -> str | None:
        year, month, day, hour, minute = (self.store.raw(a) for a in CLOCK_REGISTERS)
        try:
            moment = datetime(2000 + year, month, day, hour, minute)  # type: ignore[operator,arg-type]
        except TypeError, ValueError:
            return None
        return moment.strftime("%Y-%m-%d %H:%M")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.registers_attributes(CLOCK_REGISTERS)


class HewalexLastDataSensor(HewalexEntity, SensorEntity):
    """When controller data last arrived, to the second, e.g. "2026-12-13 10:15:42".

    Kiedy ostatnio przyszły dane sterownika, co do sekundy, np. „2026-12-13 10:15:42”.

    Always available, so during an outage it shows when the data stopped. Seconds were asked
    for by the user (2026-12-15); with ekontrol the state changes every ~3 s. The time is
    worked out once per data arrival, so it does not flicker between two seconds.
    Zawsze dostępny, więc podczas przerwy pokazuje, kiedy dane przestały przychodzić. Sekundy
    na prośbę użytkownika (2026-12-15); przy ekontrol stan zmienia się co ok. 3 s. Czas jest
    liczony raz na każde przyjście danych, więc nie przeskakuje między dwiema sekundami.
    """

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "last_data", diagnostic=True)
        self._written: str | None = None
        self._arrival: float | None = None  # listener's last_data_at / znacznik z odbiornika
        self._text: str | None = None

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str | None:
        listener = self.coordinator.listener
        arrival = listener.last_data_at
        if arrival is None:
            return None
        if arrival != self._arrival:
            silent = listener.seconds_since_data() or 0.0
            moment = dt_util.now() - timedelta(seconds=silent)
            self._arrival, self._text = arrival, moment.strftime("%Y-%m-%d %H:%M:%S")
        return self._text

    @callback
    def _handle_coordinator_update(self) -> None:
        value = self.native_value
        if value != self._written:
            self._written = value
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._written = self.native_value


class HewalexScheduleModeSensor(HewalexEntity, SensorEntity):
    """Program mode now, like the ekontrol portal: inactive, eco or comfort.

    Tryb programu teraz, jak w portalu ekontrol: nieaktywny, ekonomiczny albo komfort.
    """

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: HewalexCoordinator,
        key: str,
        on: tuple[int, ...],
        comfort: tuple[int, ...],
        *,
        enabled: bool,
    ) -> None:
        self._on, self._comfort = on, comfort
        self._attr_options = list(SCHEDULE_MODE_STATES)
        super().__init__(
            coordinator, key, watch={*on, *comfort, REG_WEEKDAY, REG_HOUR},
            required=(*on, *comfort), enabled=enabled,
        )  # fmt: skip

    @property
    def native_value(self) -> str | None:
        on = program_active(self.store, self._on)
        comfort = program_active(self.store, self._comfort)
        if on is None or comfort is None:
            return None
        return "inactive" if not on else "comfort" if comfort else "eco"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.registers_attributes((*self._on, *self._comfort))
