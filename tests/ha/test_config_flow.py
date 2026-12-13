"""Tests of the config and options flows / testy config flow i opcji."""

from __future__ import annotations

import socket
from collections.abc import Generator
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hewalex.const import (
    CONF_SOURCE_HOST,
    CONF_T15_CONTACT,
    CONF_TIMEOUT,
    DOMAIN,
)
from replay import replay

SERIAL = "1234567"
REQ_76 = bytes.fromhex("6904018400000c0c02000100408000024c00f758")


@pytest.fixture(autouse=True)
def no_setup() -> Generator[None]:
    """Do not start the integration after the flow / bez uruchamiania integracji po flow."""
    with patch("custom_components.hewalex.async_setup_entry", return_value=True):
        yield


@pytest.fixture(autouse=True)
def short_wait() -> Generator[None]:
    with patch("custom_components.hewalex.config_flow.WAIT_FOR_DATA_SECONDS", 1):
        yield


async def _start(hass: HomeAssistant, user_input: dict) -> dict:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def _finish(hass: HomeAssistant, result: dict) -> dict:
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["progress_action"] == "wait_for_data"
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(result["flow_id"])


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            return False
    return True


async def test_flow_success(hass: HomeAssistant, port: int, records: list) -> None:
    result = await _start(hass, {CONF_PORT: port, CONF_SOURCE_HOST: "127.0.0.1"})
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Hewalex PCCO"
    assert result["result"].unique_id == SERIAL
    assert result["data"] == {CONF_PORT: port, CONF_SOURCE_HOST: "127.0.0.1"}
    assert result["options"] == {CONF_TIMEOUT: 5, CONF_T15_CONTACT: False}
    assert _port_free(port)  # the flow stopped listening / flow przestał słuchać


async def test_flow_no_data(hass: HomeAssistant, port: int) -> None:
    result = await _finish(hass, await _start(hass, {CONF_PORT: port}))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_data"}
    assert _port_free(port)


async def test_flow_wrong_source(hass: HomeAssistant, port: int, records: list) -> None:
    result = await _start(hass, {CONF_PORT: port, CONF_SOURCE_HOST: "192.168.1.250"})
    await replay(records[:20], "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["errors"] == {"base": "wrong_source"}


async def test_flow_no_frames(hass: HomeAssistant, port: int) -> None:
    result = await _start(hass, {CONF_PORT: port})
    await replay([(0.0, b"hello")], "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["errors"] == {"base": "no_frames"}


async def test_flow_no_controller_data(hass: HomeAssistant, port: int) -> None:
    result = await _start(hass, {CONF_PORT: port})
    await replay([(0.0, REQ_76)], "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["errors"] == {"base": "no_controller_data"}


async def test_flow_retry_after_error(hass: HomeAssistant, port: int, records: list) -> None:
    result = await _finish(hass, await _start(hass, {CONF_PORT: port}))
    assert result["errors"] == {"base": "no_data"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PORT: port})
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_flow_invalid_host(hass: HomeAssistant, port: int) -> None:
    result = await _start(hass, {CONF_PORT: port, CONF_SOURCE_HOST: "not-an-ip"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_SOURCE_HOST: "invalid_host"}


async def test_flow_port_in_use(hass: HomeAssistant, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as blocker:
        blocker.bind(("0.0.0.0", port))
        result = await _start(hass, {CONF_PORT: port})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_bind"}


async def test_flow_same_serial_aborts(hass: HomeAssistant, port: int, records: list) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: 1}).add_to_hass(hass)
    result = await _start(hass, {CONF_PORT: port})
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_flow_same_port_aborts(hass: HomeAssistant, port: int) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="other", data={CONF_PORT: port}).add_to_hass(hass)
    result = await _start(hass, {CONF_PORT: port})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_flow_closed_while_waiting(hass: HomeAssistant, port: int) -> None:
    result = await _start(hass, {CONF_PORT: port})
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert not _port_free(port)
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    assert _port_free(port)


async def test_options_polling_needs_converter(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: 1}, options={CONF_TIMEOUT: 5}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    base = {CONF_TIMEOUT: 5, CONF_T15_CONTACT: False, "polling": "with_ekontrol"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], base)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"converter_host": "invalid_host"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "converter_host": "192.168.1.20", "poll_phys": 4}
    )
    assert result["errors"] == {"poll_phys": "address_taken"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "converter_host": " 192.168.1.20 "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["converter_host"] == "192.168.1.20"
    assert entry.options["poll_phys"] == 5


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: 1}, options={CONF_TIMEOUT: 5}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TIMEOUT: 10, CONF_T15_CONTACT: True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {
        CONF_TIMEOUT: 10, CONF_T15_CONTACT: True, "polling": "off", "converter_port": 4196,
        "poll_interval": 20, "poll_phys": 5, "poll_log": 4,
    }  # fmt: skip
