"""Config flow: port, optional converter IP, then wait for data from the heat pump.

Config flow: port, opcjonalny adres IP konwertera, potem czekanie na dane z pompy ciepła.

The flow listens (never sends) until the controller's serial number appears on the bus;
it becomes the unique ID. If nothing usable arrives, the form explains what was seen.
Flow słucha (nic nie wysyła), aż na magistrali pojawi się numer seryjny sterownika; staje
się on unikalnym ID. Jeśli nic użytecznego nie przyjdzie, formularz wyjaśnia, co było widać.
"""

from __future__ import annotations

import asyncio
import ipaddress
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_CONVERTER_HOST,
    CONF_CONVERTER_PORT,
    CONF_POLL_INTERVAL,
    CONF_POLL_LOG,
    CONF_POLL_PHYS,
    CONF_POLLING,
    CONF_SOURCE_HOST,
    CONF_T15_CONTACT,
    CONF_TIMEOUT,
    DEFAULT_CONVERTER_PORT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_POLL_LOG,
    DEFAULT_POLL_PHYS,
    DEFAULT_PORT,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    POLLING_OFF,
    POLLING_WITH_EKONTROL,
    REG_SERIAL_NUMBER,
    RESERVED_PHYS,
    WAIT_FOR_DATA_SECONDS,
)
from .geco import GecoListener

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        vol.Optional(CONF_SOURCE_HOST): str,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=60)
        ),
        vol.Required(CONF_T15_CONTACT, default=False): bool,
        vol.Required(CONF_POLLING, default=POLLING_OFF): SelectSelector(
            SelectSelectorConfig(
                options=[POLLING_OFF, POLLING_WITH_EKONTROL],
                translation_key="polling",
                mode=SelectSelectorMode.LIST,
            )
        ),
        vol.Optional(CONF_CONVERTER_HOST): str,
        vol.Required(CONF_CONVERTER_PORT, default=DEFAULT_CONVERTER_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        vol.Required(CONF_POLL_INTERVAL, default=DEFAULT_POLL_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=3600)
        ),
        vol.Required(CONF_POLL_PHYS, default=DEFAULT_POLL_PHYS): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=254)
        ),
        vol.Required(CONF_POLL_LOG, default=DEFAULT_POLL_LOG): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
    }
)


def _valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


class HewalexConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Hewalex heat pump / konfiguracja pompy ciepła Hewalex."""

    VERSION = 1
    MINOR_VERSION = 2  # 1.2: controller time enabled (see __init__.async_migrate_entry)

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._listener: GecoListener | None = None
        self._wait_task: asyncio.Task[int | None] | None = None
        self._serial: int | None = None
        self._errors: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HewalexOptionsFlow:
        return HewalexOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the port and the optional converter IP / pytanie o port i IP konwertera."""
        errors, self._errors = self._errors, {}
        if user_input is not None:
            port: int = user_input[CONF_PORT]
            source = (user_input.get(CONF_SOURCE_HOST) or "").strip()
            self._async_abort_entries_match({CONF_PORT: port})
            if source:
                try:
                    ipaddress.ip_address(source)
                except ValueError:
                    errors[CONF_SOURCE_HOST] = "invalid_host"
            if not errors:
                listener = GecoListener(source_host=source or None)
                try:
                    await listener.start(port=port)
                except OSError:
                    errors["base"] = "cannot_bind"
                else:
                    self._listener = listener
                    self._data = {CONF_PORT: port}
                    if source:
                        self._data[CONF_SOURCE_HOST] = source
                    return await self.async_step_wait()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input or self._data),
            errors=errors,
            description_placeholders={"seconds": str(WAIT_FOR_DATA_SECONDS)},
        )

    async def async_step_wait(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Listen until the serial number arrives / słuchaj aż przyjdzie numer seryjny."""
        if self._wait_task is None:
            self._wait_task = self.hass.async_create_task(self._async_wait_for_serial())
        if not self._wait_task.done():
            return self.async_show_progress(
                step_id="wait",
                progress_action="wait_for_data",
                progress_task=self._wait_task,
                description_placeholders={"seconds": str(WAIT_FOR_DATA_SECONDS)},
            )

        task, self._wait_task = self._wait_task, None
        self._serial = task.result()
        if self._serial is None:
            self._errors = {"base": self._diagnose()}
        if self._listener is not None:
            # Free the port before the entry starts listening / zwolnij port przed startem wpisu
            await self._listener.async_stop()
            self._listener = None
        if self._serial is None:
            return self.async_show_progress_done(next_step_id="user")
        return self.async_show_progress_done(next_step_id="finish")

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the entry / utworzenie wpisu."""
        await self.async_set_unique_id(str(self._serial))
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"{MANUFACTURER} {MODEL}",
            data=self._data,
            options={CONF_TIMEOUT: DEFAULT_TIMEOUT, CONF_T15_CONTACT: False},
        )

    async def _async_wait_for_serial(self) -> int | None:
        listener = self._listener
        assert listener is not None
        found = asyncio.Event()

        def on_update(changed: set[int]) -> None:
            if REG_SERIAL_NUMBER in changed:
                found.set()

        listener.on_update = on_update
        try:
            async with asyncio.timeout(WAIT_FOR_DATA_SECONDS):
                await found.wait()
        except TimeoutError:
            return None
        return listener.store.raw(REG_SERIAL_NUMBER)

    def _diagnose(self) -> str:
        """Explain why no serial number arrived / dlaczego nie przyszedł numer seryjny."""
        assert self._listener is not None
        stats = self._listener.stats
        if stats.datagrams == 0:
            return "wrong_source" if stats.ignored_datagrams else "no_data"
        if stats.frames == 0:
            return "no_frames"
        return "no_controller_data"

    def _stop_listener(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    @callback
    def async_remove(self) -> None:
        """Flow closed by the user: stop listening / użytkownik zamknął okno: koniec nasłuchu."""
        if self._wait_task is not None:
            self._wait_task.cancel()
        self._stop_listener()


class HewalexOptionsFlow(OptionsFlowWithReload):
    """Options: unavailability time, input T15, active polling.

    Opcje: czas do niedostępności, wejście T15, aktywne odpytywanie.
    """

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = (user_input.get(CONF_CONVERTER_HOST) or "").strip()
            if host:
                user_input[CONF_CONVERTER_HOST] = host
            else:
                user_input.pop(CONF_CONVERTER_HOST, None)
            if user_input[CONF_POLLING] != POLLING_OFF:
                if not _valid_ip(host):
                    errors[CONF_CONVERTER_HOST] = "invalid_host"
                if user_input[CONF_POLL_PHYS] in RESERVED_PHYS:
                    errors[CONF_POLL_PHYS] = "address_taken"
            if not errors:
                return self.async_create_entry(data=user_input)

        # The converter IP filter from the setup is a good first guess
        # Filtr IP konwertera z konfiguracji to dobra pierwsza podpowiedź
        suggested = dict(self.config_entry.options)
        if CONF_CONVERTER_HOST not in suggested and self.config_entry.data.get(CONF_SOURCE_HOST):
            suggested[CONF_CONVERTER_HOST] = self.config_entry.data[CONF_SOURCE_HOST]
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, user_input or suggested
            ),
            errors=errors,
        )
