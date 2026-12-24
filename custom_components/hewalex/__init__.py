"""Hewalex heat pumps (PCCO, G-426 controller): RS485 over UDP.

Pompy ciepła Hewalex (PCCO, sterownik G-426): RS485 przez UDP.

By default the integration only listens to the traffic between the controller and the ekontrol
module, forwarded by an RS485-to-Ethernet converter, and never sends anything to the bus. Only
in a polling mode chosen by the user does it send its own read requests: next to ekontrol in
its quiet windows, or without ekontrol as the only master (not tested on a real device). Only
with writing settings turned on does it write settings, also in ekontrol's quiet windows.
Domyślnie integracja tylko słucha ruchu między sterownikiem a modułem ekontrol, przesyłanego
przez konwerter RS485-Ethernet, i nic nie wysyła na magistralę. Własne zapytania odczytu wysyła
tylko w trybie odpytywania wybranym przez użytkownika: obok ekontrol w jego oknach ciszy albo
bez ekontrol jako jedyny master (nie testowane na prawdziwym urządzeniu). Nastawy zapisuje
tylko po włączeniu zapisu nastaw, także w oknach ciszy ekontrol.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_CONVERTER_HOST,
    CONF_CONVERTER_PORT,
    CONF_POLL_INTERVAL,
    CONF_POLL_LOG,
    CONF_POLL_PHYS,
    CONF_POLLING,
    CONF_SOURCE_HOST,
    CONF_WRITE_SETTINGS,
    DEFAULT_CONVERTER_PORT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_POLL_LOG,
    DEFAULT_POLL_PHYS,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    POLLING_WITH_EKONTROL,
    POLLING_WITHOUT_EKONTROL,
    SILENCE_CHECK_INTERVAL,
)
from .coordinator import HewalexCoordinator
from .geco import GecoListener
from .geco.frame import Frame, Function
from .geco.poller import EKONTROL_PHYS, EkontrolSync, Poller

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]

type HewalexConfigEntry = ConfigEntry[HewalexCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: HewalexConfigEntry) -> bool:
    """Start listening / start nasłuchu."""
    port: int = entry.data[CONF_PORT]
    listener = GecoListener(source_host=entry.data.get(CONF_SOURCE_HOST))
    try:
        await listener.start(port=port)
    except OSError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_bind",
            translation_placeholders={"port": str(port), "error": str(err)},
        ) from err
    entry.async_on_unload(listener.stop)

    coordinator = HewalexCoordinator(hass, entry, listener)
    entry.runtime_data = coordinator
    entry.async_on_unload(
        async_track_time_interval(hass, coordinator.async_check_silence, SILENCE_CHECK_INTERVAL)
    )

    assert entry.unique_id is not None  # serial number from the config flow / numer seryjny
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.unique_id)},
        manufacturer=MANUFACTURER,
        model=MODEL,
        name=f"{MANUFACTURER} {MODEL}",
        serial_number=entry.unique_id,
    )
    coordinator.device_id = device.id

    polling = entry.options.get(CONF_POLLING) in (POLLING_WITH_EKONTROL, POLLING_WITHOUT_EKONTROL)
    if polling or entry.options.get(CONF_WRITE_SETTINGS, False):
        _start_master(hass, entry, coordinator, polling=polling)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _update_registry(hass, entry, coordinator)
    return True


def make_sync() -> EkontrolSync:
    """ekontrol rhythm tracker; separate so tests can speed it up.

    Śledzenie rytmu ekontrol; osobno, żeby testy mogły go przyspieszyć.
    """
    return EkontrolSync()


def _start_master(
    hass: HomeAssistant,
    entry: HewalexConfigEntry,
    coordinator: HewalexCoordinator,
    *,
    polling: bool,
) -> None:
    """Send our own frames (user's choice): read requests in a polling mode, and writes of
    settings when writing is on / wysyłaj własne ramki (wybór użytkownika): zapytania odczytu
    w trybie odpytywania i zapisy nastaw, gdy zapis jest włączony.

    Both use the same ekontrol tracker: without ekontrol it only waits for a quiet bus, and if
    ekontrol shows up after all, frames go only into its quiet windows. Reads and writes share
    one poller, so they never overlap.
    Oba używają tego samego śledzenia ekontrol: bez ekontrol czeka tylko na cichą magistralę,
    a gdy ekontrol jednak się pojawi, ramki idą tylko w jego okna ciszy. Odczyty i zapisy mają
    wspólny poller, więc nigdy się nie nakładają.
    """
    options = entry.options
    poller = Poller(
        coordinator.listener,
        (options[CONF_CONVERTER_HOST], options.get(CONF_CONVERTER_PORT, DEFAULT_CONVERTER_PORT)),
        interval=options.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
        sync=make_sync(),
        address=(
            options.get(CONF_POLL_PHYS, DEFAULT_POLL_PHYS),
            options.get(CONF_POLL_LOG, DEFAULT_POLL_LOG),
        ),
    )
    coordinator.poller = poller
    entry.async_on_unload(poller.close)
    if not polling:
        return  # only writes, on demand / tylko zapisy na żądanie
    coordinator.poller_task = entry.async_create_background_task(
        hass, poller.run(), f"{DOMAIN} polling"
    )
    if options.get(CONF_POLLING) == POLLING_WITHOUT_EKONTROL:
        entry.async_on_unload(coordinator.listener.add_frame_handler(_ekontrol_warning()))


def _ekontrol_warning() -> Callable[[Frame, float], None]:
    """Warn once when ekontrol is heard in the mode without ekontrol.

    Ostrzeż raz, gdy w trybie bez ekontrol słychać ekontrol.
    """
    warned = False

    def watch(frame: Frame, _now: float) -> None:
        nonlocal warned
        if (
            not warned
            and frame.src_phys == EKONTROL_PHYS
            and frame.function in (Function.READ_REQUEST, Function.WRITE_REQUEST)
        ):
            warned = True
            _LOGGER.warning(
                "ekontrol is on the bus although the mode without ekontrol is set; requests "
                "go only into its quiet windows. Choose the mode with ekontrol in the options"
            )

    return watch


def _update_registry(
    hass: HomeAssistant, entry: HewalexConfigEntry, coordinator: HewalexCoordinator
) -> None:
    """Keep the entity registry in line with the entities this version creates.

    - Remove entities this version no longer creates, e.g. after changing the T15 option or
      turning writing on (a setting's sensor becomes a number).
    - Enable entities that are enabled by default but registered as disabled by the
      integration: Home Assistant restores that state when a removed device is added again,
      and older versions created some of them disabled. Entities the user disabled stay
      disabled. Home Assistant reloads the entry 30 s later and adds them.

    Rejestr encji zgodny z encjami, które tworzy ta wersja:
    - usuwa encje, których ta wersja już nie tworzy, np. po zmianie opcji T15 albo włączeniu
      zapisu (sensor nastawy staje się encją number);
    - włącza encje domyślnie włączone, a w rejestrze wyłączone przez integrację: Home Assistant
      przywraca ten stan przy ponownym dodaniu usuniętego urządzenia, a starsze wersje
      tworzyły część z nich jako wyłączone. Wyłączone przez użytkownika zostają wyłączone.
      Home Assistant przeładowuje wpis 30 s później i dodaje je.
    """
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        key = (entity.domain, entity.unique_id)
        if key not in coordinator.unique_ids:
            # Also the sensor of a setting once writing is on (a number instead)
            # Także sensor nastawy po włączeniu zapisu (zamiast niego number)
            registry.async_remove(entity.entity_id)
        elif (
            entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            and key in coordinator.enabled_by_default
        ):
            registry.async_update_entity(entity.entity_id, disabled_by=None)


def _enable_sensor(hass: HomeAssistant, entry: HewalexConfigEntry, key: str) -> None:
    """Enable a sensor the integration created disabled; keep the user's choice.

    Włącz sensor utworzony przez integrację jako wyłączony; wybór użytkownika zostaje.
    """
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.unique_id}_{key}")
    if entity_id is None:
        return
    disabled_by = registry.async_get(entity_id).disabled_by  # type: ignore[union-attr]
    if disabled_by is er.RegistryEntryDisabler.INTEGRATION:
        registry.async_update_entity(entity_id, disabled_by=None)


async def async_migrate_entry(hass: HomeAssistant, entry: HewalexConfigEntry) -> bool:
    """Update entries from older versions / aktualizacja wpisów ze starszych wersji.

    Entities that became enabled by default are enabled also where an older version created
    them disabled (unless the user disabled them).
    Encje, które stały się domyślnie włączone, włączamy też tam, gdzie starsza wersja utworzyła
    je jako wyłączone (chyba że wyłączył je użytkownik).
    1.1 -> 1.2 (v0.2.1): controller time / czas sterownika.
    1.2 -> 1.3: required room temperature CO1, comfort and eco (1176, 1178)
    / wymagana temperatura pokojowa CO1, komfort i ekonomiczny (1176, 1178).
    """
    if entry.version > 1:
        return False  # downgrade from a future version / powrót z przyszłej wersji
    if entry.minor_version < 2:
        _enable_sensor(hass, entry, "controller_clock")
        hass.config_entries.async_update_entry(entry, minor_version=2)
    if entry.minor_version < 3:
        for key in ("p1176", "p1178"):
            _enable_sensor(hass, entry, key)
        hass.config_entries.async_update_entry(entry, minor_version=3)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HewalexConfigEntry) -> bool:
    """Stop listening and wait until the port is free / koniec nasłuchu, port znów wolny."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator = entry.runtime_data
        if (task := coordinator.poller_task) is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await coordinator.listener.async_stop()
    return unloaded
