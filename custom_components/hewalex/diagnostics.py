"""Diagnostics: bus statistics and all known register values, without the serial number.

Diagnostyka: statystyka magistrali i wszystkie znane wartości rejestrów, bez numeru seryjnego.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import HewalexConfigEntry
from .const import CONF_SOURCE_HOST, REG_SERIAL_NUMBER

TO_REDACT = {CONF_SOURCE_HOST, "unique_id", "serial_number"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HewalexConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    listener = coordinator.listener
    values = {
        f"p{address}": value
        for address, value in sorted(coordinator.store.values().items())
        if address != REG_SERIAL_NUMBER
    }
    silent = listener.seconds_since_data()
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "available": coordinator.last_update_success,
        "seconds_since_data": None if silent is None else round(silent, 1),
        "bus": listener.stats.as_dict(),
        "registers_known": len(values),
        "registers_total": len(coordinator.store.registers),
        "values": values,
    }
