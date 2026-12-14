"""Binary sensors: connection, flags, bits, alarm, hourly programs, thermostats.

Czujniki dwustanowe: łączność, flagi, bity, alarm, programy godzinowe, termostaty.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HewalexConfigEntry
from .catalog import (
    BINARY,
    BITS,
    CLOSED_HEATS,
    ROOM_INPUTS,
    SCHEDULES,
    SPECS,
    T15_INPUT,
    BitGroup,
    ScheduleSpec,
    Spec,
)
from .const import CONF_T15_CONTACT, DEFAULT_T15_CONTACT
from .coordinator import HewalexCoordinator
from .entity import HewalexEntity
from .geco.registers import NO_SENSOR_RAW

REG_WEEKDAY = 123  # 0 = Monday ... 6 = Sunday / 0 = poniedziałek ... 6 = niedziela
REG_HOUR = 124
DAY_GROUPS = ("monday_friday", "saturday", "sunday")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    registers = coordinator.store.registers
    entities: list[BinarySensorEntity] = [
        HewalexConnectionSensor(coordinator),
        HewalexAlarmSensor(coordinator),
    ]
    for spec in SPECS.values():
        if spec.platform == BINARY:
            diagnostic = (
                registers[spec.address].writable if spec.diagnostic is None else spec.diagnostic
            )
            entities.append(HewalexFlagSensor(coordinator, spec, diagnostic))
    for address, group in BITS.items():
        entities.extend(
            HewalexBitSensor(coordinator, address, bit, group) for bit in range(len(group.bits))
        )
    entities.extend(HewalexScheduleSensor(coordinator, schedule) for schedule in SCHEDULES)
    entities.extend(
        HewalexThermostatSensor(coordinator, address, mode, enabled=address == 152)
        for address, mode in ROOM_INPUTS.items()
    )
    if entry.options.get(CONF_T15_CONTACT, DEFAULT_T15_CONTACT):
        entities.append(HewalexContactSensor(coordinator, T15_INPUT))
    coordinator.add_unique_ids(entity.unique_id for entity in entities)
    async_add_entities(entities)


class HewalexConnectionSensor(HewalexEntity, BinarySensorEntity):
    """On while controller data keeps arriving / włączony, dopóki przychodzą dane sterownika.

    Always available, so it shows the connection state instead of turning unavailable.
    Zawsze dostępny, więc pokazuje stan łączności zamiast stać się niedostępnym.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "connection", diagnostic=True)
        self._written: bool | None = None

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return (
            self.coordinator.last_update_success
            and self.coordinator.listener.last_data_at is not None
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.is_on != self._written:
            self._written = self.is_on
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._written = self.is_on


class HewalexFlagSensor(HewalexEntity, BinarySensorEntity):
    """Register that is on when its value is above 0 / rejestr włączony, gdy wartość > 0."""

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec, diagnostic: bool) -> None:
        self.address = spec.address
        super().__init__(
            coordinator, spec.key, watch={spec.address}, enabled=spec.enabled,
            diagnostic=diagnostic,
        )  # fmt: skip
        if spec.problem:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        raw = self.store.raw(self.address)
        return None if raw is None else raw > 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address, self.store.raw(self.address))


class HewalexBitSensor(HewalexEntity, BinarySensorEntity):
    """One bit of a register / jeden bit rejestru."""

    def __init__(
        self, coordinator: HewalexCoordinator, address: int, bit: int, group: BitGroup
    ) -> None:
        self.address = address
        self.bit = bit
        super().__init__(
            coordinator, f"p{address}_{bit}", watch={address}, enabled=group.bits[bit].enabled,
            diagnostic=group.diagnostic,
        )  # fmt: skip
        if group.device_class:
            self._attr_device_class = BinarySensorDeviceClass(group.device_class)

    @property
    def is_on(self) -> bool | None:
        raw = self.store.raw(self.address)
        return None if raw is None else bool(raw >> self.bit & 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # The whole register, as the old bit sensors had it, and which bit this is
        # Cały rejestr, jak w dawnych czujnikach bitów, i który to bit
        raw = self.store.raw(self.address)
        return {**self.register_attributes(self.address, raw), "bit": self.bit}


ALARM_GROUPS = {address: group for address, group in BITS.items() if group.alarm}


class HewalexAlarmSensor(HewalexEntity, BinarySensorEntity):
    """On when any alarm bit is set; the attribute lists them.

    Włączony, gdy ustawiony jest jakikolwiek bit alarmu; atrybut je wymienia.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "alarm", watch=ALARM_GROUPS, required=())

    def _active(self) -> list[str]:
        active = []
        for address, group in ALARM_GROUPS.items():
            raw = self.store.raw(address) or 0
            active.extend(
                bit.en
                for number, bit in enumerate(group.bits)
                if raw >> number & 1 and number not in group.skip_in_alarm
            )
        return active

    @property
    def available(self) -> bool:
        return super().available and any(self.store.raw(a) is not None for a in ALARM_GROUPS)

    @property
    def is_on(self) -> bool:
        return bool(self._active())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"active": self._active(), **self.registers_attributes(list(ALARM_GROUPS))}


class HewalexScheduleSensor(HewalexEntity, BinarySensorEntity):
    """On when the hourly program is active now / włączony, gdy program godzinowy jest aktywny.

    Day and hour come from the controller clock, or from Home Assistant if it is not known yet.
    Bit 0 = 00:00-01:00, ..., bit 23 = 23:00-24:00 (confirmed on 2026-12-09).
    Dzień i godzina pochodzą z zegara sterownika albo z Home Assistant, jeśli zegar nieznany.
    """

    def __init__(self, coordinator: HewalexCoordinator, schedule: ScheduleSpec) -> None:
        self.schedule = schedule
        super().__init__(
            coordinator, schedule.key, watch={*schedule.registers, REG_WEEKDAY, REG_HOUR},
            required=schedule.registers, enabled=schedule.enabled,
        )  # fmt: skip

    def _now(self) -> tuple[int, int]:
        """(weekday 0 = Monday, hour) / (dzień tygodnia 0 = poniedziałek, godzina)."""
        weekday, hour = self.store.raw(REG_WEEKDAY), self.store.raw(REG_HOUR)
        if weekday is None or hour is None:
            now = dt_util.now()
            weekday, hour = now.weekday(), now.hour
        return weekday, hour

    def _register_for(self, weekday: int) -> int:
        registers = self.schedule.registers
        if len(registers) == 1:
            return registers[0]
        return registers[2] if weekday == 6 else registers[1] if weekday == 5 else registers[0]

    @property
    def is_on(self) -> bool | None:
        weekday, hour = self._now()
        raw = self.store.raw(self._register_for(weekday))
        return None if raw is None else bool(raw >> hour & 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        names = DAY_GROUPS if len(self.schedule.registers) == 3 else ("every_day",)
        attributes = self.registers_attributes(self.schedule.registers)
        for name, address in zip(names, self.schedule.registers, strict=True):
            raw = self.store.raw(address) or 0
            attributes[name] = [hour for hour in range(24) if raw >> hour & 1]
        return attributes


class HewalexThermostatSensor(HewalexEntity, BinarySensorEntity):
    """Room input used as a thermostat: on = heating demand.

    Wejście pokojowe jako termostat: włączony = żądanie grzania.

    Available only when the controller is set to a thermostat mode (mode register > 0).
    The input reads -50.0 when the contact is open and 130.0 when it is closed.
    Dostępny tylko, gdy sterownik ma ustawiony tryb termostatu (rejestr trybu > 0).
    Wejście pokazuje -50,0 przy rozwartym styku i 130,0 przy zwartym.
    """

    def __init__(
        self, coordinator: HewalexCoordinator, address: int, mode: int, *, enabled: bool
    ) -> None:
        self.address = address
        self.mode = mode
        super().__init__(
            coordinator, f"p{address}_thermostat", watch={address, mode}, enabled=enabled
        )

    @property
    def available(self) -> bool:
        return super().available and bool(self.store.raw(self.mode))

    @property
    def is_on(self) -> bool | None:
        raw, mode = self.store.raw(self.address), self.store.raw(self.mode)
        if raw is None or mode is None:
            return None
        closed = raw != NO_SENSOR_RAW
        return closed if mode in CLOSED_HEATS else not closed

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address, self.store.value(self.address))


class HewalexContactSensor(HewalexEntity, BinarySensorEntity):
    """Temperature input wired to a contact: on = closed (as the old Node-RED flow did).

    Wejście temperatury z podłączonym stykiem: włączony = zwarty (jak w dawnym Node-RED).
    """

    def __init__(self, coordinator: HewalexCoordinator, address: int) -> None:
        self.address = address
        super().__init__(coordinator, f"p{address}_contact", watch={address})

    @property
    def is_on(self) -> bool | None:
        raw = self.store.raw(self.address)
        return None if raw is None else raw != NO_SENSOR_RAW

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address, self.store.value(self.address))
