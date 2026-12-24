"""Config flow: port, optional converter IP and mode, then wait for the serial number.

Config flow: port, opcjonalny adres IP konwertera i tryb, potem czekanie na numer seryjny.

With ekontrol the flow only listens (never sends) until the controller's serial number appears
on the bus; it becomes the unique ID. In the mode without ekontrol (not tested on a real device)
the flow first listens whether ekontrol is there after all and, if the bus is silent, asks the
controller for the block with the serial number itself. If nothing usable arrives, the form
explains what was seen.
Przy ekontrol flow tylko słucha (nic nie wysyła), aż na magistrali pojawi się numer seryjny
sterownika; staje się on unikalnym ID. W trybie bez ekontrol (nie testowanym na prawdziwym
urządzeniu) flow najpierw słucha, czy ekontrol jednak jest, a gdy magistrala milczy, sam pyta
sterownik o blok z numerem seryjnym. Jeśli nic użytecznego nie przyjdzie, formularz wyjaśnia,
co było widać.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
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
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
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
    CONF_WRITE_SETTINGS,
    DEFAULT_CONVERTER_PORT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_POLL_LOG,
    DEFAULT_POLL_PHYS,
    DEFAULT_PORT,
    DEFAULT_T15_CONTACT,
    DEFAULT_TIMEOUT,
    DOMAIN,
    EKONTROL_CHECK_SECONDS,
    MANUFACTURER,
    MIN_POLL_INTERVAL,
    MODEL,
    POLLING_MODES,
    POLLING_OFF,
    POLLING_WITHOUT_EKONTROL,
    REG_SERIAL_NUMBER,
    RESERVED_PHYS,
    SERIAL_QUERY_ATTEMPTS,
    WAIT_FOR_DATA_SECONDS,
)
from .geco import GecoListener
from .geco.frame import Frame, Function
from .geco.poller import EKONTROL_PHYS, Poller
from .geco.registers import PCCO_READ_BLOCKS


def _number(minimum: int, maximum: int) -> vol.All:
    """A whole number typed into a box, not a slider / liczba całkowita w polu, nie suwak.

    Home Assistant shows a plain integer with a range under 256 as a slider.
    Home Assistant pokazuje zwykłą liczbę z zakresem mniejszym niż 256 jako suwak.
    """
    return vol.All(
        NumberSelector(
            NumberSelectorConfig(min=minimum, max=maximum, step=1, mode=NumberSelectorMode.BOX)
        ),
        vol.Coerce(int),
    )


# Every field has a default (or is checked in the flow), so none is marked as required: the
# frontend's asterisk would only puzzle / każde pole ma wartość domyślną (albo jest sprawdzane
# w flow), więc żadne nie jest oznaczone jako wymagane: gwiazdka tylko by myliła
MODE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(POLLING_MODES),
        translation_key="polling",
        mode=SelectSelectorMode.LIST,
    )
)

# Polling fields, the same in the setup and in the options / pola odpytywania, te same przy
# dodawaniu i w opcjach
POLLING_FIELDS = {
    vol.Optional(CONF_CONVERTER_HOST): str,  # checked when polling / sprawdzany w trybie
    vol.Optional(CONF_CONVERTER_PORT, default=DEFAULT_CONVERTER_PORT): _number(1, 65535),
    vol.Optional(CONF_POLL_INTERVAL, default=DEFAULT_POLL_INTERVAL): _number(
        MIN_POLL_INTERVAL, 3600
    ),
    vol.Optional(CONF_POLL_PHYS, default=DEFAULT_POLL_PHYS): _number(1, 254),
    vol.Optional(CONF_POLL_LOG, default=DEFAULT_POLL_LOG): _number(1, 65535),
}

# One form: Home Assistant cannot show fields depending on the chosen mode, so the polling
# fields are always there, described as needed only for polling (a second step for them went
# unnoticed, and the interval and addresses were missing, user 2026-12-15 and 2026-12-21).
# Jeden formularz: HA nie pokazuje pól zależnie od wybranego trybu, więc pola odpytywania są
# zawsze, z opisem „tylko przy odpytywaniu” (drugi krok był niezauważalny, a interwału
# i adresów brakowało, użytkownik 2026-12-15 i 2026-12-21).
USER_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): _number(1, 65535),
        vol.Optional(CONF_SOURCE_HOST): str,
        vol.Optional(CONF_POLLING, default=POLLING_OFF): MODE_SELECTOR,
        **POLLING_FIELDS,
    }
)

OPTIONS_SCHEMA = vol.Schema(
    {
        # Connection, kept in the entry data / połączenie, trzymane w danych wpisu
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): _number(1, 65535),
        vol.Optional(CONF_SOURCE_HOST): str,
        vol.Optional(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): _number(1, 60),
        vol.Optional(CONF_T15_CONTACT, default=DEFAULT_T15_CONTACT): bool,
        vol.Optional(CONF_POLLING, default=POLLING_OFF): MODE_SELECTOR,
        # Only in the options: turned on on purpose, after the setup (user 2026-12-24)
        # Tylko w opcjach: włączany świadomie, po dodaniu urządzenia (użytkownik 2026-12-24)
        vol.Optional(CONF_WRITE_SETTINGS, default=False): bool,
        **POLLING_FIELDS,
    }
)

SERIAL_BLOCK = PCCO_READ_BLOCKS[0]  # (100, 60): holds the serial number 106-109 / numer seryjny


def _valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def _port_free(port: int) -> bool:
    """Can we listen on this UDP port? / czy można słuchać na tym porcie UDP?"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            return False
    return True


class HewalexConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Hewalex heat pump / konfiguracja pompy ciepła Hewalex."""

    VERSION = 1
    # 1.2: controller time enabled, 1.3: CO1 room temperatures enabled (async_migrate_entry)
    # 1.2: włączony czas sterownika, 1.3: włączone temperatury pokojowe CO1
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._mode: str = POLLING_OFF
        self._polling: dict[str, Any] = {}  # converter, interval, addresses
        self._listener: GecoListener | None = None
        self._wait_task: asyncio.Task[int | None] | None = None
        self._serial: int | None = None
        self._errors: dict[str, str] = {}
        self._query_error: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HewalexOptionsFlow:
        return HewalexOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Port, sender IP, mode and polling / port, nadawca, tryb i odpytywanie."""
        errors, self._errors = self._errors, {}
        if user_input is not None:
            port: int = user_input[CONF_PORT]
            source = (user_input.get(CONF_SOURCE_HOST) or "").strip()
            host = (user_input.get(CONF_CONVERTER_HOST) or "").strip()
            mode = user_input.get(CONF_POLLING, POLLING_OFF)
            self._async_abort_entries_match({CONF_PORT: port})
            if source and not _valid_ip(source):
                errors[CONF_SOURCE_HOST] = "invalid_host"
            if mode != POLLING_OFF:
                if not _valid_ip(host):
                    errors[CONF_CONVERTER_HOST] = "invalid_host"
                if user_input[CONF_POLL_PHYS] in RESERVED_PHYS:
                    errors[CONF_POLL_PHYS] = "address_taken"
            if (
                mode == POLLING_WITHOUT_EKONTROL
                and user_input[CONF_POLL_INTERVAL] >= DEFAULT_TIMEOUT * 60
            ):
                # The entry starts with the default unavailability time / wpis zaczyna
                # z domyślnym czasem do niedostępności
                errors[CONF_POLL_INTERVAL] = "interval_too_long"
            if not errors:
                self._data = {CONF_PORT: port}
                if source:
                    self._data[CONF_SOURCE_HOST] = source
                self._mode = mode
                self._polling = (
                    {}
                    if mode == POLLING_OFF
                    else {
                        CONF_CONVERTER_HOST: host,
                        **{
                            key: user_input[key]
                            for key in (
                                CONF_CONVERTER_PORT,
                                CONF_POLL_INTERVAL,
                                CONF_POLL_PHYS,
                                CONF_POLL_LOG,
                            )
                        },
                    }
                )
                if await self._async_bind():
                    return await self.async_step_wait()
                errors["base"] = "cannot_bind"

        suggested = user_input or {**self._data, CONF_POLLING: self._mode, **self._polling}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
            description_placeholders={"seconds": str(WAIT_FOR_DATA_SECONDS)},
        )

    async def async_step_wait(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Listen (or ask) until the serial number arrives / słuchaj (lub pytaj) o numer."""
        querying = self._mode == POLLING_WITHOUT_EKONTROL
        if self._wait_task is None:
            self._query_error = None
            self._wait_task = self.hass.async_create_task(
                self._async_query_serial() if querying else self._async_wait_for_serial()
            )
        if not self._wait_task.done():
            return self.async_show_progress(
                step_id="wait",
                progress_action="query_serial" if querying else "wait_for_data",
                progress_task=self._wait_task,
                description_placeholders={
                    "seconds": str(WAIT_FOR_DATA_SECONDS),
                    "check": str(EKONTROL_CHECK_SECONDS),
                },
            )

        task, self._wait_task = self._wait_task, None
        self._serial = task.result()
        if self._serial is None:
            self._errors = {"base": self._query_error or self._diagnose()}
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
        options: dict[str, Any] = {
            CONF_TIMEOUT: DEFAULT_TIMEOUT,
            CONF_T15_CONTACT: DEFAULT_T15_CONTACT,
        }
        if self._mode != POLLING_OFF:
            options |= {CONF_POLLING: self._mode, **self._polling}
        return self.async_create_entry(
            title=f"{MANUFACTURER} {MODEL}", data=self._data, options=options
        )

    async def _async_bind(self) -> bool:
        """Start listening on the chosen port / start nasłuchu na wybranym porcie."""
        listener = GecoListener(source_host=self._data.get(CONF_SOURCE_HOST))
        try:
            await listener.start(port=self._data[CONF_PORT])
        except OSError:
            return False
        self._listener = listener
        return True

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

    async def _async_query_serial(self) -> int | None:
        """Without ekontrol: ask the controller for the serial number (sends frames).

        Bez ekontrol: zapytaj sterownik o numer seryjny (wysyła ramki).

        Nothing is sent if ekontrol is heard: two masters would collide.
        Nic nie jest wysyłane, jeśli słychać ekontrol: dwa mastery by kolidowały.
        """
        listener = self._listener
        assert listener is not None
        ekontrol_seen = False

        def watch(frame: Frame, _now: float) -> None:
            nonlocal ekontrol_seen
            if frame.src_phys == EKONTROL_PHYS and frame.function in (
                Function.READ_REQUEST,
                Function.WRITE_REQUEST,
            ):
                ekontrol_seen = True

        remove = listener.add_frame_handler(watch)
        poller = Poller(
            listener,
            (self._polling[CONF_CONVERTER_HOST], self._polling[CONF_CONVERTER_PORT]),
            address=(self._polling[CONF_POLL_PHYS], self._polling[CONF_POLL_LOG]),
        )
        try:
            await asyncio.sleep(EKONTROL_CHECK_SECONDS)
            for attempt in range(SERIAL_QUERY_ATTEMPTS):
                if ekontrol_seen:
                    self._query_error = "ekontrol_present"
                    return None
                if attempt:
                    await asyncio.sleep(1.0)
                frame = await poller.read(*SERIAL_BLOCK)
                serial = listener.store.raw(REG_SERIAL_NUMBER)
                if frame is not None and not frame.is_error and serial is not None:
                    return serial
        finally:
            poller.close()
            remove()
        self._query_error = "no_answer"
        return None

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
    """Options: UDP port and IP filter, unavailability time, input T15, mode, writing settings
    and polling.

    Opcje: port UDP i filtr IP, czas do niedostępności, wejście T15, tryb, zapis nastaw
    i odpytywanie.

    The port and the IP filter live in the entry data (the setup needs them); they are shown
    here too, so that everything can be changed in one place (user's decision 2026-12-14).
    Port i filtr IP są w danych wpisu (potrzebne przy konfiguracji); są pokazane także tutaj,
    żeby wszystko dało się zmienić w jednym miejscu (decyzja użytkownika 2026-12-14).
    """

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            options = dict(user_input)
            data = self._connection(options, errors)
            host = (options.get(CONF_CONVERTER_HOST) or "").strip()
            if host:
                options[CONF_CONVERTER_HOST] = host
            else:
                options.pop(CONF_CONVERTER_HOST, None)
            mode = options[CONF_POLLING]
            # Polling and writing both send to the converter / odpytywanie i zapis nadają
            if mode != POLLING_OFF or options[CONF_WRITE_SETTINGS]:
                if not _valid_ip(host):
                    errors[CONF_CONVERTER_HOST] = "invalid_host"
                if options[CONF_POLL_PHYS] in RESERVED_PHYS:
                    errors[CONF_POLL_PHYS] = "address_taken"
            if (
                mode == POLLING_WITHOUT_EKONTROL
                and options[CONF_POLL_INTERVAL] >= options[CONF_TIMEOUT] * 60
            ):
                # Our reads are the only data: the entities would go unavailable between them
                # Nasze odczyty to jedyne dane: encje stawałyby się niedostępne między nimi
                errors[CONF_POLL_INTERVAL] = "interval_too_long"
            if not errors:
                if data != entry.data:
                    self.hass.config_entries.async_update_entry(entry, data=data)
                    if options == dict(entry.options):
                        # Home Assistant reloads only when the options change
                        # Home Assistant przeładowuje wpis tylko przy zmianie opcji
                        self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_create_entry(data=options)

        suggested: dict[str, Any] = {**entry.options, CONF_PORT: entry.data[CONF_PORT]}
        if entry.data.get(CONF_SOURCE_HOST):
            suggested[CONF_SOURCE_HOST] = entry.data[CONF_SOURCE_HOST]
            # The converter IP filter is a good first guess / filtr IP to dobra podpowiedź
            suggested.setdefault(CONF_CONVERTER_HOST, entry.data[CONF_SOURCE_HOST])
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, user_input or suggested
            ),
            errors=errors,
        )

    def _connection(self, options: dict[str, Any], errors: dict[str, str]) -> dict[str, Any]:
        """Move the port and the IP filter from the form to the entry data.

        Przenosi port i filtr IP z formularza do danych wpisu.
        """
        entry = self.config_entry
        port = options.pop(CONF_PORT, entry.data[CONF_PORT])
        source = (options.pop(CONF_SOURCE_HOST, None) or "").strip()
        if source and not _valid_ip(source):
            errors[CONF_SOURCE_HOST] = "invalid_host"
        if port != entry.data[CONF_PORT]:
            others = self.hass.config_entries.async_entries(DOMAIN)
            if any(o.entry_id != entry.entry_id and o.data.get(CONF_PORT) == port for o in others):
                errors[CONF_PORT] = "port_taken"
            elif not _port_free(port):
                errors[CONF_PORT] = "cannot_bind"
        data = {**entry.data, CONF_PORT: port}
        data.pop(CONF_SOURCE_HOST, None)
        if source:
            data[CONF_SOURCE_HOST] = source
        return data
