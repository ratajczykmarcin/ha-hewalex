"""Base entity / encja bazowa."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .attributes import STATIC_ATTRIBUTES, register_attributes, registers_attributes
from .const import DOMAIN
from .coordinator import HewalexCoordinator
from .geco import RegisterStore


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

    def register_attributes(self, address: int, value: Any) -> dict[str, Any]:
        """Node-RED-style attributes of a register / atrybuty rejestru jak w Node-RED."""
        return register_attributes(self.store.registers[address], value)

    def registers_attributes(self, addresses: Sequence[int]) -> dict[str, Any]:
        """The same for several registers, with raw values / to samo dla kilku rejestrów."""
        registers = [self.store.registers[address] for address in addresses]
        return registers_attributes(registers, [self.store.raw(a) for a in addresses])
