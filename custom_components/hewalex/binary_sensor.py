"""Binary sensors / czujniki dwustanowe."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HewalexConfigEntry
from .coordinator import HewalexCoordinator
from .entity import HewalexEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([HewalexConnectionSensor(entry.runtime_data)])


class HewalexConnectionSensor(HewalexEntity, BinarySensorEntity):
    """On while controller data keeps arriving / włączony, dopóki przychodzą dane sterownika.

    Always available, so it shows the connection state instead of turning unavailable.
    Zawsze dostępny, więc pokazuje stan łączności zamiast stać się niedostępnym.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "connection"

    def __init__(self, coordinator: HewalexCoordinator) -> None:
        super().__init__(coordinator, "connection")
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
