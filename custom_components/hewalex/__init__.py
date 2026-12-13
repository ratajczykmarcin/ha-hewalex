"""Hewalex heat pumps (PCCO, G-426 controller): passive RS485 listener over UDP.

Pompy ciepła Hewalex (PCCO, sterownik G-426): pasywny nasłuch RS485 przez UDP.

The integration only listens to the traffic between the controller and the ekontrol module,
forwarded by an RS485-to-Ethernet converter. It never sends anything to the bus.
Integracja tylko słucha ruchu między sterownikiem a modułem ekontrol, przesyłanego przez
konwerter RS485-Ethernet. Nigdy nic nie wysyła na magistralę.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_SOURCE_HOST, DOMAIN, MANUFACTURER, MODEL, SILENCE_CHECK_INTERVAL
from .coordinator import HewalexCoordinator
from .geco import GecoListener

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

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

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _remove_stale_entities(hass, entry, coordinator.unique_ids)
    return True


def _remove_stale_entities(
    hass: HomeAssistant, entry: HewalexConfigEntry, unique_ids: set[str]
) -> None:
    """Remove entities this version no longer creates, e.g. after changing the T15 option.

    Usuwa encje, których ta wersja już nie tworzy, np. po zmianie opcji T15.
    """
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id not in unique_ids:
            registry.async_remove(entity.entity_id)


async def async_migrate_entry(hass: HomeAssistant, entry: HewalexConfigEntry) -> bool:
    """Update entries from older versions / aktualizacja wpisów ze starszych wersji.

    1.1 -> 1.2 (v0.2.1): the controller time became enabled by default; enable it also where
    version 0.2.0 created it disabled (unless the user disabled it).
    1.1 -> 1.2 (v0.2.1): czas sterownika jest domyślnie włączony; włącz go też tam, gdzie
    wersja 0.2.0 utworzyła go jako wyłączony (chyba że wyłączył go użytkownik).
    """
    if entry.version > 1:
        return False  # downgrade from a future version / powrót z przyszłej wersji
    if entry.minor_version < 2:
        registry = er.async_get(hass)
        clock = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.unique_id}_controller_clock"
        )
        if clock is not None:
            disabled_by = registry.async_get(clock).disabled_by  # type: ignore[union-attr]
            if disabled_by is er.RegistryEntryDisabler.INTEGRATION:
                registry.async_update_entity(clock, disabled_by=None)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HewalexConfigEntry) -> bool:
    """Stop listening and wait until the port is free / koniec nasłuchu, port znów wolny."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.listener.async_stop()
    return unloaded
