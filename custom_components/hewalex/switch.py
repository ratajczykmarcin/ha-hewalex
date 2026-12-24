"""Settings switched on and off: switch entities, only when the user turned writing on.

Nastawy włączane i wyłączane: encje switch, tylko gdy użytkownik włączył zapis.

Like the numbers, each one replaces its binary sensor while writing is on (one entity per
setting) and its state always comes from the controller:
- hot water heating (1160) and guest mode (1372): on = 1, off = 0; the controller ends the
  guest mode itself once the water is heated (user 2026-12-24), and the switch follows;
- the heat storage program (1246, 1250, 1254): on = all hours of every day, off = no hour
  (variant B, user 2026-12-24); it shows whether the program is active now, so hours set in
  the ekontrol portal show too, and switching overwrites them.
Tak jak pola liczbowe, każda zastępuje swój czujnik binarny przy włączonym zapisie (jedna
encja na nastawę), a jej stan zawsze pochodzi ze sterownika:
- grzanie CWU (1160) i tryb gościa (1372): włączony = 1, wyłączony = 0; tryb gościa sterownik
  kończy sam po nagrzaniu wody (użytkownik 2026-12-24), a przełącznik to pokazuje;
- program magazynu ciepła (1246, 1250, 1254): włączony = wszystkie godziny każdego dnia,
  wyłączony = żadna godzina (wariant B, użytkownik 2026-12-24); pokazuje, czy program działa
  teraz, więc godziny ustawione w portalu ekontrol też widać, a przełączenie je nadpisuje.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HewalexConfigEntry
from .catalog import SCHEDULE_SWITCHES, SCHEDULES, SPECS, SWITCH_SETTINGS, ScheduleSpec, Spec
from .const import CONF_WRITE_SETTINGS
from .coordinator import HewalexCoordinator
from .entity import HewalexEntity, HewalexScheduleEntity
from .geco.limits import ALL_HOURS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = []
    if entry.options.get(CONF_WRITE_SETTINGS, False):
        entities.extend(
            HewalexSettingSwitch(coordinator, SPECS[address]) for address in SWITCH_SETTINGS
        )
        entities.extend(
            HewalexScheduleSwitch(coordinator, schedule)
            for schedule in SCHEDULES
            if schedule.key in SCHEDULE_SWITCHES
        )
    coordinator.add_entities(SWITCH_DOMAIN, entities)
    async_add_entities(entities)


class HewalexSettingSwitch(HewalexEntity, SwitchEntity):
    """A setting that is on (1) or off (0) / nastawa włączona (1) albo wyłączona (0)."""

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec) -> None:
        self.address = spec.address
        # Enabled by default: the user asked for these settings / domyślnie włączona
        super().__init__(coordinator, spec.key, watch={spec.address})

    @property
    def is_on(self) -> bool | None:
        raw = self.store.raw(self.address)
        return None if raw is None else raw > 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_value(self.address, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_value(self.address, 0)


class HewalexScheduleSwitch(HewalexScheduleEntity, SwitchEntity):
    """An hourly program used as a switch / program godzinowy używany jako przełącznik."""

    def __init__(self, coordinator: HewalexCoordinator, schedule: ScheduleSpec) -> None:
        super().__init__(coordinator, schedule)
        self._attr_entity_registry_enabled_default = True

    @property
    def is_on(self) -> bool | None:
        return self._active()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._schedule_attributes()

    async def _set_all(self, raw: int) -> None:
        # One write per day group, like ekontrol does / jeden zapis na grupę dni, jak ekontrol
        for address in self.schedule.registers:
            await self.coordinator.async_set_value(address, raw)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set_all(ALL_HOURS)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set_all(0)
