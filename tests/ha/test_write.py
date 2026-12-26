"""Tests of writing settings in Home Assistant, against the simulated controller.

Testy zapisu nastaw w Home Assistant, z symulowanym sterownikiem.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Generator
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.components.number import ATTR_VALUE, SERVICE_SET_VALUE
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_PORT,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hewalex.catalog import NUMBER_SETTINGS, SWITCH_SETTINGS, WRITABLE_SETTINGS
from custom_components.hewalex.const import (
    CONF_CONVERTER_HOST,
    CONF_CONVERTER_PORT,
    CONF_TIMEOUT,
    CONF_WRITE_SETTINGS,
    DOMAIN,
)
from custom_components.hewalex.diagnostics import async_get_config_entry_diagnostics
from custom_components.hewalex.geco.limits import WRITABLE
from custom_components.hewalex.geco.poller import EkontrolSync
from simulator import ControllerSimulator, memory_from_capture

FIXTURE = Path(__file__).parents[1] / "fixtures" / "capture_20261209_cwu_change.jsonl"
SERIAL = "1234567"  # anonymized in the fixture / zanonimizowany
CWU_ECO = 1072


def test_writable_lists_match() -> None:
    # The catalog (entities) and geco (writes) keep their own copy / każdy ma swoją kopię
    assert WRITABLE_SETTINGS == WRITABLE


def _fast_sync() -> EkontrolSync:
    return EkontrolSync(
        poll_period=0.8, after_poll=0.2, guard=0.12, cycle_period=3.0, series_length=0.7,
        write_period=2.2, write_length=0.05, event_guard=0.2, activity_hold=0.15,
        quiet_gap=0.01, presence_timeout=3.0, events_timeout=5.0,
    )  # fmt: skip


@pytest.fixture
def fast_sync() -> Generator[None]:
    """ekontrol's rhythm sped up, as played by the simulator below; short write pauses.

    Przyspieszony rytm ekontrol, tak jak odgrywa go symulator niżej; krótkie przerwy zapisu.
    """
    with (
        patch("custom_components.hewalex.make_sync", _fast_sync),
        patch("custom_components.hewalex.geco.poller.WRITE_RETRY_DELAY", 0.05),
        patch("custom_components.hewalex.geco.poller.CONFIRM_DELAY", 0.05),
        patch("custom_components.hewalex.geco.poller.WRITE_SPACING", 0.2),
    ):
        yield


@pytest.fixture
async def controller(port: int) -> AsyncGenerator[ControllerSimulator]:
    """Simulated converter and controller with ekontrol on the bus / symulacja z ekontrol."""
    simulator = ControllerSimulator(
        memory_from_capture(FIXTURE), ("127.0.0.1", port), answer_delay=0.008, answer_time=0.01
    )
    await simulator.start()
    simulator.start_ekontrol(
        poll_period=0.8, cycle_period=3.0, series_spacing=0.03, first_series_after=0.1,
        write_period=2.2, quiet_after=0.12,
    )  # fmt: skip
    yield simulator
    await simulator.stop()


def _writing_entry(hass: HomeAssistant, port: int, converter_port: int) -> MockConfigEntry:
    """Listen only, with writing settings on / tylko nasłuch, z włączonym zapisem nastaw."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: port}, version=1, minor_version=3,
        options={
            CONF_TIMEOUT: 5, CONF_WRITE_SETTINGS: True,
            CONF_CONVERTER_HOST: "127.0.0.1", CONF_CONVERTER_PORT: converter_port,
        },
    )  # fmt: skip
    entry.add_to_hass(hass)
    return entry


async def _wait(condition, timeout: float = 15.0) -> None:
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.05)


def _entity_id(hass: HomeAssistant, platform: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{SERIAL}_p{CWU_ECO}")


async def test_one_entity_per_setting(hass: HomeAssistant, port: int, send_capture) -> None:
    # Writing on: the sensor (from an earlier start) gives way to a number in Controls
    # Zapis włączony: sensor (z wcześniejszego startu) ustępuje encji number w Konfiguracji
    entry = _writing_entry(hass, port, 9)
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_p{CWU_ECO}", config_entry=entry
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(sensor.entity_id) is None
    number_id = _entity_id(hass, "number")
    assert number_id is not None
    assert registry.async_get(number_id).entity_category is None  # type: ignore[union-attr]
    coordinator = entry.runtime_data
    await send_capture(port, coordinator.listener)
    state = hass.states.get(number_id)
    assert state is not None
    assert float(state.state) == coordinator.store.value(CWU_ECO)
    assert state.attributes["min"] == 10
    assert state.attributes["max"] == 65  # the panel's range / zakres panelu
    assert state.attributes["step"] == 1
    assert state.attributes["unit_of_measurement"] == "°C"
    assert state.attributes["adr"] == CWU_ECO
    # Nothing is sent until a value is written / nic nie jest wysyłane bez zapisu
    assert coordinator.poller is not None and coordinator.poller_task is None
    assert coordinator.listener.sent_datagrams == 0
    assert (await async_get_config_entry_diagnostics(hass, entry))["polling"]["write_settings"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_every_setting_is_one_entity(hass: HomeAssistant, port: int) -> None:
    # Numbers and switches together in Controls, instead of their sensors (user 2026-12-26)
    # Pola w Konfiguracji i przełączniki w Sterowaniu zamiast ich sensorów
    entry = _writing_entry(hass, port, 9)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)

    def entity(platform: str, key: str) -> er.RegistryEntry | None:
        entity_id = registry.async_get_entity_id(platform, DOMAIN, f"{SERIAL}_{key}")
        return None if entity_id is None else registry.async_get(entity_id)

    for address in NUMBER_SETTINGS:
        number = entity("number", f"p{address}")
        assert number is not None and number.disabled_by is None, address
        assert number.entity_category is None, address  # Controls / Sterowanie
        assert entity("sensor", f"p{address}") is None, address
    for key in (*(f"p{address}" for address in SWITCH_SETTINGS), "schedule_heat_storage"):
        switch = entity("switch", key)
        assert switch is not None and switch.disabled_by is None, key
        assert switch.entity_category is None  # Controls / Sterowanie
        assert entity("binary_sensor", key) is None, key
    # Status sensors stay / czujniki stanu zostają: guest mode, heat storage
    assert entity("binary_sensor", "p464") is not None
    assert entity("binary_sensor", "p433") is not None
    # Its own name, not the sensor's "Guest mode (setting)" / własna nazwa, nie nazwa sensora
    guest = hass.states.get(entity("switch", "p1372").entity_id)  # type: ignore[union-attr]
    assert guest is not None and guest.name.endswith("Guest mode, hot water")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_writing_off_keeps_the_sensor(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _entity_id(hass, "sensor") is not None
    assert _entity_id(hass, "number") is None
    assert entry.runtime_data.poller is None
    await hass.config_entries.async_unload(entry.entry_id)


async def _ready(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    """Set up and wait until ekontrol is learned and the value known; the number's entity ID.

    Uruchom i czekaj, aż ekontrol będzie poznany, a wartość znana; entity ID encji number.
    """
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    sync = coordinator.poller.sync
    await _wait(
        lambda: coordinator.store.raw(CWU_ECO) is not None and not sync.learning(sync._clock())
    )
    number_id = _entity_id(hass, "number")
    assert number_id is not None
    return number_id


async def _set(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        NUMBER_DOMAIN, SERVICE_SET_VALUE, {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: value},
        blocking=True,
    )  # fmt: skip


async def test_set_value_writes_the_controller(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    entry = _writing_entry(hass, port, controller.port)
    number_id = await _ready(hass, entry)
    coordinator = entry.runtime_data
    new = 41.0 if coordinator.store.value(CWU_ECO) != 41.0 else 42.0
    await _set(hass, number_id, new)
    await hass.async_block_till_done()
    # The state comes from the confirming read / stan pochodzi z odczytu potwierdzającego
    assert float(hass.states.get(number_id).state) == new  # type: ignore[union-attr]
    assert controller.writes == [(CWU_ECO, int(new * 10).to_bytes(2, "little"), (5, 4))]
    assert coordinator.poller.stats.writes_confirmed == 1
    # The same value again sends nothing / ta sama wartość niczego nie wysyła
    await _set(hass, number_id, new)
    assert len(controller.writes) == 1
    await hass.config_entries.async_unload(entry.entry_id)


async def test_two_quick_changes_end_without_error(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    # Two values sent at once (seen on the RPi, 2026-12-24) / dwie wartości naraz (RPi)
    controller.write_busy_time = 0.1
    entry = _writing_entry(hass, port, controller.port)
    number_id = await _ready(hass, entry)
    await asyncio.gather(_set(hass, number_id, 41), _set(hass, number_id, 40))
    await hass.async_block_till_done()
    assert float(hass.states.get(number_id).state) == 40  # type: ignore[union-attr]
    stats = entry.runtime_data.poller.stats
    assert (stats.writes_failed, stats.write_errors) == (0, 0)
    await hass.config_entries.async_unload(entry.entry_id)


async def _switch(hass: HomeAssistant, entity_id: str, on: bool) -> None:
    await hass.services.async_call(
        SWITCH_DOMAIN, SERVICE_TURN_ON if on else SERVICE_TURN_OFF, {ATTR_ENTITY_ID: entity_id},
        blocking=True,
    )  # fmt: skip


async def test_hot_water_heating_switch(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    entry = _writing_entry(hass, port, controller.port)
    await _ready(hass, entry)
    switch_id = er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{SERIAL}_p1160")
    assert switch_id is not None
    await _switch(hass, switch_id, False)
    assert hass.states.get(switch_id).state == STATE_OFF  # type: ignore[union-attr]
    await _switch(hass, switch_id, True)
    assert hass.states.get(switch_id).state == STATE_ON  # type: ignore[union-attr]
    assert [(start, data) for start, data, _ in controller.writes][-2:] == [
        (1160, b"\x00\x00"), (1160, b"\x01\x00"),
    ]  # fmt: skip
    await hass.config_entries.async_unload(entry.entry_id)


async def test_heat_storage_switch_sets_every_day(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    # Variant B: all hours of every day, or none (user 2026-12-24)
    # Wariant B: wszystkie godziny każdego dnia albo żadna (użytkownik 2026-12-24)
    entry = _writing_entry(hass, port, controller.port)
    await _ready(hass, entry)
    coordinator = entry.runtime_data
    await _wait(lambda: all(coordinator.store.raw(a) is not None for a in (1246, 1250, 1254)))
    switch_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{SERIAL}_schedule_heat_storage"
    )
    assert switch_id is not None
    await _switch(hass, switch_id, True)
    assert hass.states.get(switch_id).state == STATE_ON  # type: ignore[union-attr]
    assert all(coordinator.store.raw(a) == 0x00FFFFFF for a in (1246, 1250, 1254))
    attributes = hass.states.get(switch_id).attributes  # type: ignore[union-attr]
    assert attributes["saturday"] == list(range(24))
    await _switch(hass, switch_id, False)
    assert hass.states.get(switch_id).state == STATE_OFF  # type: ignore[union-attr]
    assert all(coordinator.store.raw(a) == 0 for a in (1246, 1250, 1254))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_rejected_write_shows_a_message(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    controller.reject_writes = 10  # always "busy" / ciągle „zajęty”
    entry = _writing_entry(hass, port, controller.port)
    number_id = await _ready(hass, entry)
    before = hass.states.get(number_id).state  # type: ignore[union-attr]
    with pytest.raises(HomeAssistantError) as caught:
        await _set(hass, number_id, 30)
    assert caught.value.translation_key == "write_rejected"
    assert caught.value.translation_placeholders == {"code": "9"}
    assert hass.states.get(number_id).state == before  # type: ignore[union-attr]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_out_of_range_is_refused_before_sending(
    hass: HomeAssistant, port: int, fast_sync: None, controller: ControllerSimulator
) -> None:
    entry = _writing_entry(hass, port, controller.port)
    number_id = await _ready(hass, entry)
    with pytest.raises(ServiceValidationError):
        await _set(hass, number_id, 66)  # max 65 °C
    assert controller.write_requests == 0
    await hass.config_entries.async_unload(entry.entry_id)
