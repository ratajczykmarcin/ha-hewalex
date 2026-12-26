"""Base entity / encja bazowa."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .attributes import STATIC_ATTRIBUTES, register_attributes, registers_attributes
from .catalog import ScheduleSpec
from .const import DOMAIN
from .coordinator import HewalexCoordinator
from .geco import RegisterStore

REG_WEEKDAY = 123  # 0 = Monday ... 6 = Sunday / 0 = poniedziałek ... 6 = niedziela
REG_HOUR = 124
DAY_GROUPS = ("monday_friday", "saturday", "sunday")


def controller_now(store: RegisterStore) -> tuple[int, int]:
    """(weekday 0 = Monday, hour) by the controller clock, or by Home Assistant if unknown.

    (dzień tygodnia 0 = poniedziałek, godzina) według zegara sterownika albo Home Assistant.
    """
    weekday, hour = store.raw(REG_WEEKDAY), store.raw(REG_HOUR)
    if weekday is None or hour is None:
        now = dt_util.now()
        weekday, hour = now.weekday(), now.hour
    return weekday, hour


def program_register(registers: tuple[int, ...], weekday: int) -> int:
    """Register of an hourly program for the day / rejestr programu godzinowego dla dnia."""
    if len(registers) == 1:
        return registers[0]
    return registers[2] if weekday == 6 else registers[1] if weekday == 5 else registers[0]


def program_active(store: RegisterStore, registers: tuple[int, ...]) -> bool | None:
    """Is the hourly program on now? Bit 0 = 00:00-01:00 (confirmed on 2026-12-09).

    Czy program godzinowy jest teraz włączony? Bit 0 = 00:00-01:00 (potwierdzone 2026-12-09).
    """
    weekday, hour = controller_now(store)
    raw = store.raw(program_register(registers, weekday))
    return None if raw is None else bool(raw >> hour & 1)


class HewalexEntity(CoordinatorEntity[HewalexCoordinator]):
    """Entity of the heat pump device / encja urządzenia pompy ciepła.

    ``watch``: registers whose change rewrites the state. The coordinator reports every few
    seconds (ekontrol polls register 76 every ~3 s), so other updates are skipped.
    ``required``: registers that must be known for the entity to be available.
    ``watch``: rejestry, których zmiana zapisuje stan na nowo. Koordynator zgłasza co kilka
    sekund (ekontrol pyta o rejestr 76 co ok. 3 s), więc inne aktualizacje są pomijane.
    ``required``: rejestry, które muszą być znane, żeby encja była dostępna.
    """

    _attr_has_entity_name = True
    # Register details are fixed: not stored with every state in the history
    # Opis rejestru jest stały: nie zapisujemy go z każdym stanem w historii
    _unrecorded_attributes = STATIC_ATTRIBUTES

    def __init__(
        self,
        coordinator: HewalexCoordinator,
        key: str,
        *,
        watch: Iterable[int] = (),
        required: Iterable[int] | None = None,
        enabled: bool = True,
        diagnostic: bool = False,
    ) -> None:
        super().__init__(coordinator)
        unique_id = coordinator.config_entry.unique_id
        self._attr_unique_id = f"{unique_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, str(unique_id))})
        self._attr_entity_registry_enabled_default = enabled
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._watch = frozenset(watch)
        self._required = frozenset(self._watch if required is None else required)
        self._written_available: bool | None = None

    @property
    def store(self) -> RegisterStore:
        return self.coordinator.store

    @property
    def available(self) -> bool:
        store = self.store
        return super().available and all(store.raw(a) is not None for a in self._required)

    @callback
    def _handle_coordinator_update(self) -> None:
        available = self.available
        if available != self._written_available or self._watch & self.coordinator.data:
            self._written_available = available
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._written_available = self.available

    def register_attributes(self, address: int) -> dict[str, Any]:
        """Attributes of a register / atrybuty rejestru."""
        return register_attributes(self.store.registers[address], self.store.raw(address))

    def registers_attributes(self, addresses: Sequence[int]) -> dict[str, Any]:
        """The same for several registers / to samo dla kilku rejestrów."""
        registers = [self.store.registers[address] for address in addresses]
        return registers_attributes(registers, [self.store.raw(a) for a in addresses])


class HewalexScheduleEntity(HewalexEntity):
    """Hourly program: active now by the controller's clock / program godzinowy: aktywny teraz.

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

    def _active(self) -> bool | None:
        return program_active(self.store, self.schedule.registers)

    def _schedule_attributes(self) -> dict[str, Any]:
        """Programmed hours of every day group / zaprogramowane godziny każdej grupy dni."""
        names = DAY_GROUPS if len(self.schedule.registers) == 3 else ("every_day",)
        attributes = self.registers_attributes(self.schedule.registers)
        for name, address in zip(names, self.schedule.registers, strict=True):
            raw = self.store.raw(address) or 0
            attributes[name] = [hour for hour in range(24) if raw >> hour & 1]
        return attributes
