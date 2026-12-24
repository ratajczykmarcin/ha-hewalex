"""Diagnostics: bus statistics and all known register values, without the serial number.

Diagnostyka: statystyka magistrali i wszystkie znane wartości rejestrów, bez numeru seryjnego.
"""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import HewalexConfigEntry
from .const import (
    CONF_CONVERTER_HOST,
    CONF_POLLING,
    CONF_SOURCE_HOST,
    CONF_WRITE_SETTINGS,
    REG_SERIAL_NUMBER,
)

TO_REDACT = {CONF_SOURCE_HOST, CONF_CONVERTER_HOST, "unique_id", "serial_number"}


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
    polling = None
    if (poller := coordinator.poller) is not None:
        sync = poller.sync
        polling = {
            "mode": entry.options.get(CONF_POLLING),
            "write_settings": entry.options.get(CONF_WRITE_SETTINGS, False),
            "sent_datagrams": listener.sent_datagrams,
            "stats": poller.stats.as_dict(),
            "address": list(poller.address),
            "interval_s": poller.interval,
            "reads_between_series": poller.reads_between_series(),
            "request_time_s": round(poller.request_time, 3),
            "ekontrol": None
            if sync is None
            else {
                "present": sync.ekontrol_present(time.monotonic()),
                "poll_period_s": round(sync.poll_period, 2),
                "cycle_period_s": round(sync.cycle_period, 1),
                "series_length_s": round(sync.series_length, 2),
            },
        }
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "available": coordinator.last_update_success,
        "seconds_since_data": None if silent is None else round(silent, 1),
        "bus": listener.stats.as_dict(),
        "polling": polling,
        "registers_known": len(values),
        "registers_total": len(coordinator.store.registers),
        "values": values,
    }
