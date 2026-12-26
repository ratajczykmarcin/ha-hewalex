"""Settings that can be written: number entities, only when the user turned writing on.

Nastawy do zapisu: encje number, tylko gdy użytkownik włączył zapis.

Each setting is one entity (user's decision 2026-12-24): while writing is off it is a read-only
sensor (sensor.py), when it is on a number entity here (enabled by default: the user asked for
these settings), and the sensor is removed. The value always comes from the controller
(ekontrol's reads, our polling or the read that confirms a write), so a change on the panel or
in the ekontrol portal shows up here too.
Każda nastawa to jedna encja (decyzja użytkownika 2026-12-24): przy wyłączonym zapisie jest
sensorem tylko do odczytu (sensor.py), po włączeniu encją number tutaj (domyślnie włączoną:
użytkownik chciał te nastawy), a sensor jest usuwany.
Wartość zawsze pochodzi ze sterownika (odczyty ekontrol, nasze odpytywanie albo odczyt
potwierdzający zapis), więc zmiana na panelu albo w portalu ekontrol też jest tu widoczna.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import (
    DOMAIN as NUMBER_DOMAIN,
)
from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HewalexConfigEntry
from .catalog import NUMBER_SETTINGS, SPECS, Spec
from .const import CONF_WRITE_SETTINGS
from .coordinator import HewalexCoordinator
from .entity import HewalexEntity
from .geco.limits import LIMITS
from .geco.registers import Register

# Register unit -> (device class, HA unit) / jednostka rejestru -> (klasa, jednostka HA)
UNITS: dict[str, tuple[NumberDeviceClass | None, str]] = {
    "°C": (NumberDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[NumberEntity] = []
    if entry.options.get(CONF_WRITE_SETTINGS, False):
        registers = coordinator.store.registers
        entities = [
            HewalexSettingNumber(coordinator, SPECS[address], registers[address])
            for address in NUMBER_SETTINGS
        ]
    coordinator.add_entities(NUMBER_DOMAIN, entities)
    async_add_entities(entities)


class HewalexSettingNumber(HewalexEntity, NumberEntity):
    """A setting typed into a box / nastawa wpisywana w pole."""

    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: HewalexCoordinator, spec: Spec, register: Register) -> None:
        self.address = spec.address
        # No entity category: next to the switches in the Controls group (user 2026-12-26)
        # Bez kategorii: obok przełączników w grupie Sterowanie (użytkownik 2026-12-26)
        super().__init__(coordinator, spec.key, watch={spec.address})
        minimum, maximum, step = LIMITS[spec.address]
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum
        self._attr_native_step = step or register.scale
        device_class, unit = UNITS.get(register.unit or "", (None, register.unit))
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self) -> int | float | None:
        return self.store.value(self.address)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.register_attributes(self.address)

    async def async_set_native_value(self, value: float) -> None:
        """Write and wait for the confirming read; the state follows from it.

        Zapis z czekaniem na odczyt potwierdzający; z niego wynika stan.
        """
        await self.coordinator.async_set_value(self.address, value)
