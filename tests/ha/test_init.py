"""Tests of setup, unload, entities, silence detection and diagnostics.

Testy uruchamiania, zwalniania, encji, wykrywania ciszy i diagnostyki.
"""

from __future__ import annotations

import json
import socket
from time import monotonic

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hewalex.const import DOMAIN
from custom_components.hewalex.diagnostics import async_get_config_entry_diagnostics
from custom_components.hewalex.geco import FrameParser, RegisterStore, build_frame, format_version

SERIAL = "1234567"
# Numeric sensors enabled by default / sensory liczbowe domyślnie włączone
NUMERIC = (130, 132, 156, 300, 200, 322, 318, 320)


def _entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{SERIAL}_{key}")
    assert entity_id is not None, key
    return entity_id


def _expected(records: list) -> RegisterStore:
    store, parser = RegisterStore(), FrameParser()
    for stamp, data in records:
        for frame in parser.feed(data):
            store.apply(frame, stamp)
    return store


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_setup_and_unload(hass: HomeAssistant, entry: MockConfigEntry, port: int) -> None:
    await _setup(hass, entry)
    assert entry.runtime_data.listener.running
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SERIAL), entry.entry_id)
    assert device is not None
    assert device.manufacturer == "Hewalex"
    assert device.model == "PCCO"
    assert device.serial_number == SERIAL

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("0.0.0.0", port))  # the port is free again / port znów wolny


async def test_setup_port_in_use_retries(
    hass: HomeAssistant, entry: MockConfigEntry, port: int
) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as blocker:
        blocker.bind(("0.0.0.0", port))
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.SETUP_RETRY
        await hass.config_entries.async_unload(entry.entry_id)


async def test_entities_before_and_after_data(
    hass: HomeAssistant, entry: MockConfigEntry, port: int, records: list, send_capture
) -> None:
    await _setup(hass, entry)
    connection = _entity_id(hass, "binary_sensor", "connection")
    sensors = {address: _entity_id(hass, "sensor", f"p{address}") for address in NUMERIC}
    assert hass.states.get(connection).state == STATE_OFF
    assert all(hass.states.get(e).state == STATE_UNAVAILABLE for e in sensors.values())

    await send_capture(port, entry.runtime_data.listener)
    expected = _expected(records)
    assert hass.states.get(connection).state == STATE_ON
    for address, entity_id in sensors.items():
        state = hass.states.get(entity_id)
        assert float(state.state) == expected.value(address), entity_id

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SERIAL), entry.entry_id)
    assert device.sw_version == format_version(expected.raw(102)) == "2u"
    assert device.hw_version == format_version(expected.raw(104)) == "3a"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_missing_temperature_sensor_is_unknown(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    frame = build_frame(
        dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=0x50,
        start=156, count=2, data=(-500).to_bytes(2, "little", signed=True),
    )  # fmt: skip
    entry.runtime_data.listener.feed(frame)
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "sensor", "p156")).state == STATE_UNKNOWN
    await hass.config_entries.async_unload(entry.entry_id)


async def test_silence_makes_entities_unavailable(
    hass: HomeAssistant, entry: MockConfigEntry, port: int, send_capture
) -> None:
    await _setup(hass, entry)
    coordinator = entry.runtime_data
    await send_capture(port, coordinator.listener)
    connection = _entity_id(hass, "binary_sensor", "connection")
    dhw = _entity_id(hass, "sensor", "p130")
    value = hass.states.get(dhw).state

    coordinator.listener.last_data_at = monotonic() - 10 * 60  # 10 min of silence / ciszy
    coordinator.async_check_silence()
    await hass.async_block_till_done()
    assert hass.states.get(dhw).state == STATE_UNAVAILABLE
    assert hass.states.get(connection).state == STATE_OFF

    coordinator.listener.last_data_at = monotonic()  # data is back / dane wróciły
    coordinator.async_check_silence()
    await hass.async_block_till_done()
    assert hass.states.get(dhw).state == value
    assert hass.states.get(connection).state == STATE_ON
    await hass.config_entries.async_unload(entry.entry_id)


async def test_no_data_since_start_makes_unavailable(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    coordinator = entry.runtime_data
    coordinator._started = monotonic() - 10 * 60
    coordinator.async_check_silence()
    assert not coordinator.last_update_success
    await hass.config_entries.async_unload(entry.entry_id)


async def test_diagnostics_without_serial(
    hass: HomeAssistant, entry: MockConfigEntry, port: int, send_capture
) -> None:
    await _setup(hass, entry)
    await send_capture(port, entry.runtime_data.listener)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert SERIAL not in json.dumps(result)
    assert result["available"] is True
    assert result["bus"]["datagrams"] > 0
    assert result["registers_known"] == result["registers_total"] - 1  # without the serial
    assert result["values"]["p1072"] == 42.0
    await hass.config_entries.async_unload(entry.entry_id)
