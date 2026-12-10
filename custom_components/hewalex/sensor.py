"""Sensors read from controller registers / sensory odczytywane z rejestrów sterownika.

Stage 3 (skeleton) exposes a few basic values; the full set comes in stage 4.
Etap 3 (szkielet) wystawia kilka podstawowych wartości; pełny zestaw przyjdzie w etapie 4.
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HewalexConfigEntry
from .coordinator import HewalexCoordinator
from .entity import HewalexRegisterEntity
from .geco.registers import NO_SENSOR_RAW


@dataclass(frozen=True, kw_only=True)
class HewalexSensorDescription(SensorEntityDescription):
    """Sensor bound to one register / sensor powiązany z jednym rejestrem."""

    address: int


def _temperature(key: str, address: int) -> HewalexSensorDescription:
    return HewalexSensorDescription(
        key=key,
        translation_key=key,
        address=address,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
    )


SENSORS: tuple[HewalexSensorDescription, ...] = (
    _temperature("dhw_temperature", 130),  # T1
    _temperature("buffer_temperature", 132),  # T2
    _temperature("outdoor_temperature", 156),  # T14
    _temperature("air_inlet_temperature", 300),  # PC1 Ta
    HewalexSensorDescription(
        key="compressor_gear",
        translation_key="compressor_gear",
        address=200,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    HewalexSensorDescription(
        key="compressor_frequency",
        translation_key="compressor_frequency",
        address=322,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
    ),
    HewalexSensorDescription(
        key="compressor_current",
        translation_key="compressor_current",
        address=318,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=1,
    ),
    HewalexSensorDescription(
        key="supply_voltage",
        translation_key="supply_voltage",
        address=320,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(HewalexSensor(coordinator, description) for description in SENSORS)


class HewalexSensor(HewalexRegisterEntity, SensorEntity):
    """Numeric register sensor / sensor rejestru liczbowego."""

    entity_description: HewalexSensorDescription

    def __init__(
        self, coordinator: HewalexCoordinator, description: HewalexSensorDescription
    ) -> None:
        super().__init__(coordinator, description.address)
        self.entity_description = description

    @property
    def native_value(self) -> int | float | None:
        store = self.coordinator.store
        if (
            self.entity_description.device_class is SensorDeviceClass.TEMPERATURE
            and store.raw(self.address) == NO_SENSOR_RAW
        ):
            return None  # -50.0 °C = no sensor / brak czujnika
        return store.value(self.address)
