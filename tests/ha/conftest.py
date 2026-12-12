"""Fixtures for Home Assistant tests of the integration / fixtures dla testów integracji w HA."""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Awaitable, Callable, Generator
from pathlib import Path
from unittest.mock import PropertyMock, patch

import pytest
from homeassistant.const import CONF_PORT
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

# Import the integration before HA puts its own test config dir on sys.path, otherwise
# its "custom_components" package would be found instead of ours.
# Import integracji, zanim HA doda na początek sys.path swój testowy katalog konfiguracji,
# bo inaczej zostałby znaleziony jego pakiet "custom_components" zamiast naszego.
from custom_components.hewalex.const import CONF_TIMEOUT, DOMAIN
from custom_components.hewalex.geco import GecoListener
from replay import load_records, replay

FIXTURE = Path(__file__).parents[1] / "fixtures" / "capture_20261209_cwu_change.jsonl"
SERIAL = "1234567"  # anonymized in the fixture / zanonimizowany w danych testowych


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> Generator[None]:
    yield


@pytest.fixture
def all_entities_enabled() -> Generator[None]:
    """Create every entity enabled, also those disabled by default.

    Tworzy wszystkie encje jako włączone, także domyślnie wyłączone.
    """
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default",
        new_callable=PropertyMock,
        return_value=True,
    ):
        yield


@pytest.fixture(scope="session")
def records() -> list[tuple[float, bytes]]:
    return load_records(FIXTURE)


@pytest.fixture
def port() -> int:
    """A currently free UDP port / aktualnie wolny port UDP."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def entry(hass: HomeAssistant, port: int) -> MockConfigEntry:
    """Config entry added to hass, not set up yet / wpis dodany do hass, jeszcze bez setupu."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Hewalex PCCO",
        unique_id=SERIAL,
        data={CONF_PORT: port},
        options={CONF_TIMEOUT: 5},
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
def send_capture(
    hass: HomeAssistant, records: list[tuple[float, bytes]]
) -> Callable[..., Awaitable[None]]:
    """Replay the capture to a port and let HA process it / odtwórz nagranie na port."""

    async def _send(port: int, listener: GecoListener | None = None) -> None:
        await replay(records, "127.0.0.1", port, speed=0)
        if listener is not None:
            # Wait until the listener has read every datagram / czekamy na odczyt wszystkich
            async with asyncio.timeout(5):
                while listener.stats.datagrams < len(records):
                    await asyncio.sleep(0.01)
        await hass.async_block_till_done()

    return _send
