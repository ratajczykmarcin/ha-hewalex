"""Tests of the config and options flows / testy config flow i opcji."""

from __future__ import annotations

import json
import socket
from collections.abc import AsyncGenerator, Generator
from pathlib import Path
from unittest.mock import patch

import probatio
import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hewalex.config_flow import OPTIONS_SCHEMA, USER_SCHEMA
from custom_components.hewalex.const import (
    CONF_SOURCE_HOST,
    CONF_T15_CONTACT,
    CONF_TIMEOUT,
    DOMAIN,
)
from custom_components.hewalex.geco import FrameParser, GecoListener
from replay import replay
from simulator import ControllerSimulator, memory_from_capture

FIXTURE = Path(__file__).parents[1] / "fixtures" / "capture_20261209_cwu_change.jsonl"
SERIAL = "1234567"
REQ_76 = bytes.fromhex("6904018400000c0c02000100408000024c00f758")


@pytest.fixture(autouse=True)
def no_setup() -> Generator[None]:
    """Do not start the integration after the flow / bez uruchamiania integracji po flow."""
    with patch("custom_components.hewalex.async_setup_entry", return_value=True):
        yield


@pytest.fixture(autouse=True)
def short_wait() -> Generator[None]:
    with (
        patch("custom_components.hewalex.config_flow.WAIT_FOR_DATA_SECONDS", 1),
        patch("custom_components.hewalex.config_flow.EKONTROL_CHECK_SECONDS", 0.5),
        patch("custom_components.hewalex.config_flow.SERIAL_QUERY_ATTEMPTS", 1),
    ):
        yield


@pytest.fixture
def sent() -> Generator[list]:
    """Datagrams sent by any listener / datagramy wysłane przez dowolny odbiornik."""
    datagrams: list = []
    original = GecoListener.send

    def send(self: GecoListener, data: bytes, addr: tuple[str, int]) -> None:
        datagrams.append((data, addr))
        original(self, data, addr)

    with patch.object(GecoListener, "send", send):
        yield datagrams


@pytest.fixture
async def controller(port: int) -> AsyncGenerator[ControllerSimulator]:
    """Simulated converter and controller without ekontrol / symulacja bez ekontrol."""
    simulator = ControllerSimulator(
        memory_from_capture(FIXTURE), ("127.0.0.1", port), answer_delay=0.008, answer_time=0.01
    )
    await simulator.start()
    yield simulator
    await simulator.stop()


@pytest.fixture
def mute_converter() -> Generator[int]:
    """A converter port that receives but never answers / port, który odbiera i milczy."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        yield sock.getsockname()[1]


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


async def _finish_query(hass: HomeAssistant, result: dict) -> dict:
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["progress_action"] == "query_serial"
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(result["flow_id"])


async def _start_polling(
    hass: HomeAssistant, port: int, mode: str, host: str, converter_port: int, **polling: int
) -> dict:
    # One form: the mode and the polling fields together / jeden formularz: tryb i odpytywanie
    return await _start(
        hass,
        {
            CONF_PORT: port, "polling": mode, "converter_host": host,
            "converter_port": converter_port, **polling,
        },
    )  # fmt: skip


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
    # Input T15 is the flow switch S15 by default / wejście T15 domyślnie to czujnik przepływu S15
    assert result["options"] == {CONF_TIMEOUT: 5, CONF_T15_CONTACT: True}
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
        CONF_TIMEOUT: 10, CONF_T15_CONTACT: True, "polling": "off", "write_settings": False,
        "converter_port": 4196, "poll_interval": 20, "poll_phys": 5, "poll_log": 4,
    }  # fmt: skip


async def test_options_write_settings_need_converter(hass: HomeAssistant) -> None:
    # Writing sends to the converter like polling, also in the listen-only mode
    # Zapis nadaje do konwertera jak odpytywanie, także w trybie tylko nasłuchu
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: 1}, options={CONF_TIMEOUT: 5}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TIMEOUT: 5, "write_settings": True}
    )
    assert result["errors"] == {"converter_host": "invalid_host"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMEOUT: 5, "write_settings": True, "converter_host": "192.168.1.20", "poll_phys": 1},
    )
    assert result["errors"] == {"poll_phys": "address_taken"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMEOUT: 5, "write_settings": True, "converter_host": " 192.168.1.20 "},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["write_settings"] is True
    assert entry.options["polling"] == "off"
    assert entry.options["converter_host"] == "192.168.1.20"


def test_write_setting_is_only_in_the_options() -> None:
    # Turned on on purpose after the setup (user 2026-12-24) / włączany świadomie po dodaniu
    assert "write_settings" not in {str(key) for key in USER_SCHEMA.schema}
    assert "write_settings" in {str(key) for key in OPTIONS_SCHEMA.schema}


async def test_flow_with_ekontrol_mode(hass: HomeAssistant, port: int, records: list, sent) -> None:
    # Polling next to ekontrol: the flow itself still only listens
    # Odpytywanie przy ekontrol: sam flow dalej tylko słucha
    result = await _start_polling(hass, port, "with_ekontrol", " 127.0.0.1 ", 4196)
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == SERIAL
    assert result["options"] == {
        CONF_TIMEOUT: 5, CONF_T15_CONTACT: True, "polling": "with_ekontrol",
        "converter_host": "127.0.0.1", "converter_port": 4196, "poll_interval": 20,
        "poll_phys": 5, "poll_log": 4,
    }  # fmt: skip
    assert sent == []


async def test_flow_polling_settings(hass: HomeAssistant, port: int, records: list) -> None:
    # Interval and addresses in the setup form, not only in the options (user 2026-12-21)
    # Interwał i adresy w formularzu dodawania, nie tylko w opcjach (użytkownik 2026-12-21)
    result = await _start_polling(
        hass, port, "with_ekontrol", "127.0.0.1", 4196, poll_interval=45, poll_phys=6, poll_log=5
    )
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        CONF_TIMEOUT: 5, CONF_T15_CONTACT: True, "polling": "with_ekontrol",
        "converter_host": "127.0.0.1", "converter_port": 4196, "poll_interval": 45,
        "poll_phys": 6, "poll_log": 5,
    }  # fmt: skip


async def test_flow_polling_errors(hass: HomeAssistant, port: int) -> None:
    result = await _start_polling(hass, port, "with_ekontrol", "converter", 4196, poll_phys=4)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"converter_host": "invalid_host", "poll_phys": "address_taken"}
    # Without ekontrol the interval must be shorter than the 5 minutes to unavailability
    # Bez ekontrol interwał musi być krótszy niż 5 minut do niedostępności
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PORT: port, "polling": "without_ekontrol", "converter_host": "127.0.0.1",
         "poll_interval": 300},
    )  # fmt: skip
    assert result["errors"] == {"poll_interval": "interval_too_long"}
    assert _port_free(port)


async def test_flow_without_ekontrol(
    hass: HomeAssistant, port: int, controller: ControllerSimulator, sent
) -> None:
    # The integration asks for the serial number itself / integracja sama pyta o numer seryjny
    result = await _start_polling(
        hass, port, "without_ekontrol", "127.0.0.1", controller.port, poll_phys=6, poll_log=5
    )
    result = await _finish_query(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == SERIAL
    assert result["options"]["polling"] == "without_ekontrol"
    assert result["options"]["converter_port"] == controller.port
    assert len(sent) == 1  # one read of block 100 / jeden odczyt bloku 100
    assert sent[0][1] == ("127.0.0.1", controller.port)
    # Asked from the chosen address / zapytanie z wybranego adresu
    (request,) = FrameParser().feed(sent[0][0])
    assert (request.src_phys, request.src_log) == (6, 5)
    assert controller.requests == controller.answered == 1
    assert _port_free(port)


async def test_flow_without_ekontrol_but_ekontrol_heard(
    hass: HomeAssistant, port: int, records: list, mute_converter: int, sent
) -> None:
    # ekontrol on the bus: nothing is sent / ekontrol na magistrali: nic nie jest wysyłane
    result = await _start_polling(hass, port, "without_ekontrol", "127.0.0.1", mute_converter)
    await replay(records[:20], "127.0.0.1", port, speed=0)
    result = await _finish_query(hass, result)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "ekontrol_present"}
    assert sent == []
    assert _port_free(port)


async def test_flow_without_ekontrol_no_answer(
    hass: HomeAssistant, port: int, mute_converter: int, sent
) -> None:
    result = await _start_polling(hass, port, "without_ekontrol", "127.0.0.1", mute_converter)
    result = await _finish_query(hass, result)
    # Back to the form, where the converter address can be fixed / powrót do formularza
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_answer"}
    assert len(sent) == 2  # one request and its retry / zapytanie i jego ponowienie
    assert _port_free(port)


async def test_options_without_ekontrol_interval(hass: HomeAssistant) -> None:
    # Without ekontrol our reads are the only data / bez ekontrol nasze odczyty to jedyne dane
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={CONF_PORT: 1}, options={CONF_TIMEOUT: 5}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    base = {
        CONF_TIMEOUT: 1, CONF_T15_CONTACT: False, "polling": "without_ekontrol",
        "converter_host": "192.168.1.20",
    }  # fmt: skip
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "poll_interval": 60}
    )
    assert result["errors"] == {"poll_interval": "interval_too_long"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "poll_interval": 30}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["polling"] == "without_ekontrol"


@pytest.mark.parametrize("schema", [USER_SCHEMA, OPTIONS_SCHEMA])
def test_forms_have_boxes_and_no_required_marks(schema) -> None:
    # As the frontend gets them: an asterisk marks a required field and a plain integer with a
    # range under 256 becomes a slider; both puzzled the user / tak jak dostaje je frontend:
    # gwiazdka oznacza pole wymagane, a zwykła liczba z zakresem < 256 staje się suwakiem
    # The same call Home Assistant makes for the frontend / to samo wywołanie co dla frontendu
    fields = probatio.to_field_list(schema, custom_serializer=cv.custom_serializer)
    for field in fields:
        assert not field.get("required"), field["name"]
        if field.get("type") == "integer" or "number" in field.get("selector", {}):
            assert field["selector"]["number"]["mode"] == "box", field["name"]
    names = {field["name"] for field in fields}
    if "poll_interval" in names:  # at least 20 s / co najmniej 20 s
        interval = next(f for f in fields if f["name"] == "poll_interval")
        assert interval["selector"]["number"]["min"] == 20
    if "poll_phys" in names:
        assert next(f for f in fields if f["name"] == "poll_phys")["selector"]["number"] == {
            "min": 1.0, "max": 254.0, "step": 1.0, "mode": "box",
        }  # fmt: skip


@pytest.mark.parametrize("language", ["en", "pl"])
def test_form_fields_have_names_and_descriptions(language: str) -> None:
    # A field without a translation shows its raw key / pole bez tłumaczenia pokazuje surowy klucz
    path = Path(__file__).parents[2] / "custom_components" / "hewalex" / "translations"
    strings = json.loads((path / f"{language}.json").read_text(encoding="utf-8"))
    for schema, step in (
        (USER_SCHEMA, strings["config"]["step"]["user"]),
        (OPTIONS_SCHEMA, strings["options"]["step"]["init"]),
    ):
        for key in schema.schema:
            assert str(key) in step["data"], (language, str(key))
            assert str(key) in step["data_description"], (language, str(key))


FULL_OPTIONS = {
    CONF_TIMEOUT: 5, CONF_T15_CONTACT: True, "polling": "off", "write_settings": False,
    "converter_port": 4196, "poll_interval": 20, "poll_phys": 5, "poll_log": 4,
}  # fmt: skip


def _entry_with_filter(hass: HomeAssistant, options: dict) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL,
        data={CONF_PORT: 4196, CONF_SOURCE_HOST: "192.168.1.20"}, options=options,
    )  # fmt: skip
    entry.add_to_hass(hass)
    return entry


async def test_options_show_port_and_filter(hass: HomeAssistant) -> None:
    entry = _entry_with_filter(hass, {CONF_TIMEOUT: 5})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    suggested = {
        str(key): key.description["suggested_value"]
        for key in result["data_schema"].schema
        if key.description and "suggested_value" in key.description
    }
    assert suggested[CONF_PORT] == 4196
    assert suggested[CONF_SOURCE_HOST] == "192.168.1.20"


async def test_options_change_port_and_filter(hass: HomeAssistant, port: int) -> None:
    # Changed later in the options, kept in the entry data / zmiana w opcjach, w danych wpisu
    entry = _entry_with_filter(hass, {CONF_TIMEOUT: 5})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_PORT: port, CONF_SOURCE_HOST: " 192.168.1.30 "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data == {CONF_PORT: port, CONF_SOURCE_HOST: "192.168.1.30"}
    assert CONF_PORT not in entry.options
    assert CONF_SOURCE_HOST not in entry.options
    # An empty filter removes it / puste pole usuwa filtr
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_PORT: port})
    assert entry.data == {CONF_PORT: port}


async def test_options_only_port_changed_reloads(hass: HomeAssistant, port: int) -> None:
    # Home Assistant reloads by itself only when options change / HA przeładowuje sam tylko
    # przy zmianie opcji
    entry = _entry_with_filter(hass, FULL_OPTIONS)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_PORT: port, CONF_SOURCE_HOST: "192.168.1.20"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data[CONF_PORT] == port
    reload.assert_called_once_with(entry.entry_id)


async def test_options_port_errors(hass: HomeAssistant, port: int) -> None:
    entry = _entry_with_filter(hass, {CONF_TIMEOUT: 5})
    MockConfigEntry(domain=DOMAIN, unique_id="other", data={CONF_PORT: 4300}).add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_PORT: 4300})
    assert result["errors"] == {CONF_PORT: "port_taken"}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as blocker:
        blocker.bind(("0.0.0.0", port))
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_PORT: port}
        )
    assert result["errors"] == {CONF_PORT: "cannot_bind"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_PORT: 4196, CONF_SOURCE_HOST: "converter"}
    )
    assert result["errors"] == {CONF_SOURCE_HOST: "invalid_host"}
    assert entry.data == {CONF_PORT: 4196, CONF_SOURCE_HOST: "192.168.1.20"}


async def test_flow_listen_only_ignores_converter_fields(
    hass: HomeAssistant, port: int, records: list, sent
) -> None:
    # The converter fields matter only for polling / pola konwertera tylko przy odpytywaniu
    result = await _start(hass, {CONF_PORT: port, "converter_host": "not used"})
    await replay(records, "127.0.0.1", port, speed=0)
    result = await _finish(hass, result)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {CONF_TIMEOUT: 5, CONF_T15_CONTACT: True}
    assert sent == []
