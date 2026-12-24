"""Push coordinator: passes register changes from the UDP listener to the entities.

Koordynator push: przekazuje encjom zmiany rejestrów z odbiornika UDP.

There is no polling: ``data`` holds the addresses changed by the last datagram, the values
themselves live in the listener's ``RegisterStore``. A timer marks the device unavailable
after the configured time without controller data.
Nie ma odpytywania: ``data`` to adresy zmienione przez ostatni datagram, same wartości są
w ``RegisterStore`` odbiornika. Timer oznacza urządzenie jako niedostępne po zadanym czasie
bez danych ze sterownika.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from datetime import datetime
from time import monotonic
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_TIMEOUT,
    DEFAULT_TIMEOUT,
    DOMAIN,
    REG_HARDWARE_VERSION,
    REG_SOFTWARE_VERSION,
    WRITE_TIMEOUT,
)
from .geco import GecoListener, RegisterStore, format_version
from .geco.poller import Poller, WriteError

if TYPE_CHECKING:
    from . import HewalexConfigEntry

_LOGGER = logging.getLogger(__name__)

_VERSION_REGISTERS = {REG_SOFTWARE_VERSION, REG_HARDWARE_VERSION}


class HewalexCoordinator(DataUpdateCoordinator[frozenset[int]]):
    """Coordinator fed by the listener / koordynator zasilany przez odbiornik."""

    config_entry: HewalexConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: HewalexConfigEntry, listener: GecoListener
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=None)
        self.listener = listener
        self.timeout = 60 * entry.options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)
        self.data = frozenset()
        self.device_id: str | None = None  # set by async_setup_entry
        # (platform, unique ID) of the entities created by the platforms: a setting has the
        # same unique ID as a sensor and as a number / (platforma, unique ID) encji utworzonych
        # przez platformy: nastawa ma ten sam unique ID jako sensor i jako number
        self.unique_ids: set[tuple[str, str]] = set()
        # ...and of those enabled by default / ...i tych domyślnie włączonych
        self.enabled_by_default: set[tuple[str, str]] = set()
        # Active polling or writing settings, if the user turned either on; it runs its own
        # polling task only in a polling mode / aktywne odpytywanie albo zapis nastaw, jeśli
        # użytkownik włączył któreś; własne zadanie odpytywania tylko w trybie odpytywania
        self.poller: Poller | None = None
        self.poller_task: asyncio.Task[None] | None = None
        self._started = monotonic()
        listener.on_update = self._handle_changes

    @property
    def store(self) -> RegisterStore:
        """Register values / wartości rejestrów."""
        return self.listener.store

    def add_entities(self, platform: str, entities: Iterable[Entity]) -> None:
        """Remember created entities / zapamiętuje utworzone encje."""
        for entity in entities:
            if entity.unique_id:
                key = (platform, entity.unique_id)
                self.unique_ids.add(key)
                if entity.entity_registry_enabled_default:
                    self.enabled_by_default.add(key)

    async def async_set_value(self, address: int, value: float) -> int | float | None:
        """Write a setting and wait for the confirming read / zapis nastawy z potwierdzeniem.

        None when a newer value replaced this one before it was sent (it is no error).
        None, gdy przed wysłaniem tę wartość zastąpiła nowsza (to nie jest błąd).

        Errors become HomeAssistantError with a translated message (shown in the UI).
        Błędy stają się HomeAssistantError z przetłumaczonym komunikatem (widocznym w UI).
        """
        if self.poller is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="write_disabled")
        try:
            async with asyncio.timeout(WRITE_TIMEOUT):
                return await self.poller.set_value(address, value)
        except TimeoutError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="write_timeout"
            ) from err
        except WriteError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=f"write_{err.reason}",
                translation_placeholders={"code": str(err.code)},
            ) from err

    @callback
    def _handle_changes(self, changed: set[int]) -> None:
        """Called by the listener for every datagram that changed registers.

        Wywoływane przez odbiornik dla każdego datagramu, który zmienił rejestry.
        """
        if not self.last_update_success:
            _LOGGER.info("Data from the heat pump is back / dane z pompy ciepła wróciły")
        if changed & _VERSION_REGISTERS:
            self._update_device_versions()
        self.async_set_updated_data(frozenset(changed))

    @callback
    def async_check_silence(self, _now: datetime | None = None) -> None:
        """Mark unavailable after the timeout without data, available again when it returns.

        Po czasie bez danych oznacza niedostępność; gdy dane wrócą, znów dostępność.
        """
        silent = self.listener.seconds_since_data()
        if silent is None:
            silent = monotonic() - self._started
        if silent > self.timeout:
            self.async_set_update_error(
                UpdateFailed(f"no data from the heat pump for {silent:.0f} s")
            )
        elif not self.last_update_success:
            # Data arrived but changed nothing yet / dane przyszły, ale jeszcze nic nie zmieniły
            self.async_set_updated_data(frozenset())

    @callback
    def _update_device_versions(self) -> None:
        if self.device_id is None:
            return
        software = self.store.raw(REG_SOFTWARE_VERSION)
        hardware = self.store.raw(REG_HARDWARE_VERSION)
        dr.async_get(self.hass).async_update_device(
            self.device_id,
            sw_version=None if software is None else format_version(software),
            hw_version=None if hardware is None else format_version(hardware),
        )
