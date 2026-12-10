"""Base entities / encje bazowe."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HewalexCoordinator


class HewalexEntity(CoordinatorEntity[HewalexCoordinator]):
    """Entity of the heat pump device / encja urządzenia pompy ciepła."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HewalexCoordinator, key: str) -> None:
        super().__init__(coordinator)
        unique_id = coordinator.config_entry.unique_id
        self._attr_unique_id = f"{unique_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, str(unique_id))})


class HewalexRegisterEntity(HewalexEntity):
    """Entity showing one controller register / encja pokazująca jeden rejestr sterownika.

    The state is written only when its register changed or availability changed, because the
    coordinator updates every few seconds (ekontrol polls register 76 every ~3 s).
    Stan jest zapisywany tylko przy zmianie rejestru albo dostępności, bo koordynator
    aktualizuje co kilka sekund (ekontrol pyta o rejestr 76 co ok. 3 s).
    """

    def __init__(self, coordinator: HewalexCoordinator, address: int) -> None:
        super().__init__(coordinator, f"p{address}")
        self.address = address
        self.register = coordinator.store.registers[address]
        self._written_available: bool | None = None

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.store.raw(self.address) is not None

    @callback
    def _handle_coordinator_update(self) -> None:
        available = self.available
        if self.address in self.coordinator.data or available != self._written_available:
            self._written_available = available
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._written_available = self.available
