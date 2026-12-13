"""Tests of active polling in Home Assistant, against the simulated controller.

Testy aktywnego odpytywania w Home Assistant, z symulowanym sterownikiem.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Generator
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.const import CONF_PORT
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hewalex.const import (
    CONF_CONVERTER_HOST,
    CONF_CONVERTER_PORT,
    CONF_POLL_INTERVAL,
    CONF_POLLING,
    CONF_T15_CONTACT,
    CONF_TIMEOUT,
    DOMAIN,
    POLLING_WITH_EKONTROL,
    POLLING_WITHOUT_EKONTROL,
)
from custom_components.hewalex.diagnostics import async_get_config_entry_diagnostics
from custom_components.hewalex.geco.poller import EkontrolSync
from custom_components.hewalex.geco.registers import PCCO_READ_BLOCKS
from simulator import ControllerSimulator, memory_from_capture

FIXTURE = Path(__file__).parents[1] / "fixtures" / "capture_20261209_cwu_change.jsonl"
SERIAL = "1234567"  # anonymized in the fixture / zanonimizowany


@pytest.fixture
def fast_sync() -> Generator[None]:
    """ekontrol's rhythm sped up, as played by the simulator below.

    Przyspieszony rytm ekontrol, tak jak odgrywa go symulator niżej.
    """
    with patch(
        "custom_components.hewalex.make_sync",
        lambda: EkontrolSync(
            poll_period=0.8,
            after_poll=0.2,
            guard=0.12,
            cycle_period=3.0,
            series_length=0.7,
            write_period=2.2,
            write_length=0.05,
            event_guard=0.2,
            activity_hold=0.15,
            quiet_gap=0.01,
            presence_timeout=3.0,
            events_timeout=5.0,
        ),
    ):
        yield


async def _wait(condition, timeout: float = 15.0) -> None:
    async with asyncio.timeout(timeout):
        while not condition():
            await asyncio.sleep(0.05)


async def test_listen_only_never_sends(
    hass: HomeAssistant, entry: MockConfigEntry, port: int, send_capture
) -> None:
    # The default mode must not put a single frame on the bus
    # Tryb domyślny nie może wysłać na magistralę ani jednej ramki
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    await send_capture(port, coordinator.listener)
    assert coordinator.poller is None
    assert coordinator.listener.sent_datagrams == 0
    await hass.config_entries.async_unload(entry.entry_id)


async def test_polling_next_to_ekontrol(hass: HomeAssistant, port: int, fast_sync: None) -> None:
    simulator = ControllerSimulator(
        memory_from_capture(FIXTURE), ("127.0.0.1", port), answer_delay=0.008, answer_time=0.01
    )
    converter_port = await simulator.start()
    simulator.start_ekontrol(
        poll_period=0.8, cycle_period=3.0, series_spacing=0.03, first_series_after=0.1,
        write_period=2.2, quiet_after=0.12,
    )  # fmt: skip
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: port},
        options={
            CONF_TIMEOUT: 5, CONF_T15_CONTACT: False, CONF_POLLING: POLLING_WITH_EKONTROL,
            CONF_CONVERTER_HOST: "127.0.0.1", CONF_CONVERTER_PORT: converter_port,
            CONF_POLL_INTERVAL: 1.5,  # 1 read between series / 1 odczyt między seriami
        },
    )  # fmt: skip
    entry.add_to_hass(hass)
    try:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data
        poller = coordinator.poller
        assert poller is not None
        assert poller.address == (5, 4)  # one past Node-RED / numer dalej niż Node-RED
        await _wait(lambda: poller.stats.cycles >= 1)

        # Wiring test: a full read arrives (a retry is fine). Collision avoidance itself is
        # tested in tests/test_poller.py, where timing does not depend on HA's busy loop.
        # Test połączenia: pełny odczyt dociera (ponowienie dopuszczalne). Samo unikanie kolizji
        # sprawdza tests/test_poller.py, gdzie czas nie zależy od obciążonej pętli HA.
        assert poller.stats.last_cycle_complete
        assert poller.stats.responses == len(PCCO_READ_BLOCKS)
        assert coordinator.store.raw(1072) is not None
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        polling = diagnostics["polling"]
        assert polling["stats"]["responses"] == len(PCCO_READ_BLOCKS)
        assert polling["ekontrol"]["present"] is True
        assert "127.0.0.1" not in str(diagnostics["entry"])  # converter IP redacted

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert coordinator.poller_task is not None and coordinator.poller_task.done()
        sent = coordinator.listener.sent_datagrams
        await asyncio.sleep(0.3)
        assert coordinator.listener.sent_datagrams == sent  # no more requests / bez zapytań
    finally:
        await simulator.stop()


def _without_ekontrol(port: int, converter_port: int) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: port},
        options={
            CONF_TIMEOUT: 5, CONF_T15_CONTACT: False, CONF_POLLING: POLLING_WITHOUT_EKONTROL,
            CONF_CONVERTER_HOST: "127.0.0.1", CONF_CONVERTER_PORT: converter_port,
            CONF_POLL_INTERVAL: 10,
        },
    )  # fmt: skip


async def test_polling_without_ekontrol(
    hass: HomeAssistant, port: int, fast_sync: None, caplog: pytest.LogCaptureFixture
) -> None:
    # The integration is the only master: after a quiet start it reads everything itself
    # Integracja jest jedynym masterem: po cichym starcie sama odczytuje wszystko
    simulator = ControllerSimulator(
        memory_from_capture(FIXTURE), ("127.0.0.1", port), answer_delay=0.008, answer_time=0.01
    )
    entry = _without_ekontrol(port, await simulator.start())
    entry.add_to_hass(hass)
    try:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data
        poller = coordinator.poller
        assert poller is not None
        await _wait(lambda: poller.stats.cycles >= 1)
        assert poller.stats.last_cycle_complete
        assert poller.stats.responses == len(PCCO_READ_BLOCKS)
        assert simulator.collisions == 0
        assert coordinator.store.raw(1072) is not None
        polling = (await async_get_config_entry_diagnostics(hass, entry))["polling"]
        assert polling["mode"] == POLLING_WITHOUT_EKONTROL
        assert polling["ekontrol"]["present"] is False
        assert polling["reads_between_series"] is None  # no ekontrol series / brak serii
        assert "ekontrol is on the bus" not in caplog.text
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    finally:
        await simulator.stop()


async def test_without_ekontrol_warns_when_ekontrol_heard(
    hass: HomeAssistant, port: int, fast_sync: None, send_capture, caplog: pytest.LogCaptureFixture
) -> None:
    # Wrong mode chosen: the user is told, and ekontrol's windows are kept
    # Wybrany zły tryb: użytkownik dostaje ostrzeżenie, a okna ekontrol są zachowane
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as mute:
        mute.bind(("127.0.0.1", 0))
        entry = _without_ekontrol(port, mute.getsockname()[1])
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data
        await send_capture(port, coordinator.listener)
        assert caplog.text.count("ekontrol is on the bus") == 1
        assert coordinator.poller is not None and coordinator.poller.sync is not None
        assert coordinator.poller.sync.last_poll_at is not None  # ekontrol tracked / śledzony
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
