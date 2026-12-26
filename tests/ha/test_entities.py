"""Tests of the entities built from the catalog / testy encji zbudowanych z katalogu."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.hewalex.catalog import (
    BINARY,
    BITS,
    SCHEDULE_MODES,
    SCHEDULES,
    SENSOR,
    SPECS,
)
from custom_components.hewalex.const import (
    CONF_T15_CONTACT,
    CONF_TIMEOUT,
    DEFAULT_T15_CONTACT,
    DOMAIN,
)
from custom_components.hewalex.geco import build_frame

SERIAL = "1234567"


def _response(start: int, data: bytes) -> bytes:
    return build_frame(
        dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=0x50,
        start=start, count=len(data), data=data,
    )  # fmt: skip


def _u32(*values: int) -> bytes:
    return b"".join(value.to_bytes(4, "little") for value in values)


def _entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{SERIAL}_{key}")
    assert entity_id is not None, key
    return entity_id


def _state(hass: HomeAssistant, platform: str, key: str):
    return hass.states.get(_entity_id(hass, platform, key))


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _expected_entities(t15_contact: bool = DEFAULT_T15_CONTACT) -> dict[str, bool]:
    """unique_id suffix -> enabled by default / sufiks unique_id -> domyślnie włączona."""
    expected = {
        "operating_state": True, "controller_clock": True, "last_data": True,
        "connection": True, "alarm": True,
        "p152_thermostat": True, "p154_thermostat": False,
    }  # fmt: skip
    for spec in SPECS.values():
        if spec.platform in (SENSOR, BINARY) and not (spec.address == 158 and t15_contact):
            expected[spec.key] = spec.enabled
    for address, group in BITS.items():
        for number, bit in enumerate(group.bits):
            expected[f"p{address}_{number}"] = bit.enabled
    for schedule in SCHEDULES:
        expected[schedule.key] = schedule.enabled
    for mode in SCHEDULE_MODES:
        expected[mode.key] = mode.enabled
    if t15_contact:
        expected["p158_contact"] = True
    return expected


async def test_entities_and_default_enabled(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    found = {e.unique_id.removeprefix(f"{SERIAL}_"): e.disabled_by is None for e in entries}
    # The fixture entry has no T15 option: the default applies (contact, flow switch S15)
    # Wpis z fixture nie ma opcji T15: obowiązuje domyślna (styk, czujnik przepływu S15)
    assert DEFAULT_T15_CONTACT is True
    assert found == _expected_entities()
    assert sum(found.values()) > 50  # parity with the old system / parytet ze starym systemem
    await hass.config_entries.async_unload(entry.entry_id)


async def test_values_from_capture(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    port: int,
    send_capture,
    all_entities_enabled: None,
) -> None:
    await _setup(hass, entry)
    await send_capture(port, entry.runtime_data.listener)

    assert _state(hass, "sensor", "p128").state == "normal"
    operating = _state(hass, "sensor", "operating_state")
    assert operating.state == "heating"
    assert operating.attributes["flags"] == ["Heating"]
    assert _state(hass, "sensor", "controller_clock").state == "2026-12-09 21:47"
    assert _state(hass, "sensor", "p1450").state == "thermostat_closed_heats"
    assert _state(hass, "sensor", "p102").state == "2u"  # like the ekontrol portal / jak w portalu
    assert _state(hass, "sensor", "p104").state == "3a"
    assert _state(hass, "sensor", "p106").state == SERIAL
    # Parity with the old YAML sensors / zgodność ze starymi sensorami YAML
    valve = _state(hass, "sensor", "p1162")
    assert (valve.state, valve.attributes["value"]) == ("circuit", 1)
    installation = _state(hass, "sensor", "p1002")
    assert installation.state == f"configuration_{installation.attributes['value'] + 1}"
    assert _state(hass, "sensor", "p316").attributes["unit_of_measurement"] == "steps"
    last = _state(hass, "sensor", "last_data").state
    assert datetime.strptime(last, "%Y-%m-%d %H:%M:%S")  # to the second / co do sekundy

    # T12 is a thermostat (p1450 = 2): contact closed = heating demand. The temperature entity
    # still shows what the controller gives (130.0 = closed) / T12 to termostat (p1450 = 2):
    # zwarty styk = żądanie grzania; encja temperatury dalej pokazuje wartość ze sterownika
    assert float(_state(hass, "sensor", "p152").state) == 130.0
    assert _state(hass, "binary_sensor", "p152_thermostat").state == STATE_ON
    # T13 is a temperature sensor (p1122 = 0) / T13 to czujnik temperatury
    assert float(_state(hass, "sensor", "p154").state) == 21.2
    assert _state(hass, "binary_sensor", "p154_thermostat").state == STATE_UNAVAILABLE

    # Outputs p208 = 37 = bits 0, 2, 5 / wyjścia p208 = 37 = bity 0, 2, 5
    states = [_state(hass, "binary_sensor", f"p208_{bit}").state for bit in range(6)]
    assert states == [STATE_ON, STATE_OFF, STATE_ON, STATE_OFF, STATE_OFF, STATE_ON]
    assert _state(hass, "binary_sensor", "p433").state == STATE_OFF
    alarm = _state(hass, "binary_sensor", "alarm")
    assert alarm.state == STATE_OFF
    assert alarm.attributes["active"] == []
    storage = _state(hass, "binary_sensor", "schedule_heat_storage")
    assert storage.state == STATE_OFF
    assert storage.attributes == {
        **storage.attributes, "monday_friday": [], "saturday": [], "sunday": [],
    }  # fmt: skip

    # Attributes like the old Node-RED objects / atrybuty jak dawne obiekty z Node-RED
    t13 = _state(hass, "sensor", "p154").attributes
    assert {k: t13[k] for k in ("value", "raw_value", "adr", "action", "b", "multiplier")} == {
        "value": 21.2, "raw_value": 212, "adr": 154, "action": "r", "b": 2, "multiplier": 10,
    }  # fmt: skip
    assert valve.attributes["form_array"] == ["brak", "CO", "inst. CO"]
    assert (valve.attributes["action"], valve.attributes["max"]) == ("r/w", 2)
    output = _state(hass, "binary_sensor", "p208_2").attributes
    assert (output["value"], output["adr"], output["bit"]) == (37, 208, 2)
    assert len(output["array_bits_text"]) > 2
    assert operating.attributes["adr"] == 196
    assert _state(hass, "sensor", "controller_clock").attributes["adr"] == [120, 121, 122, 124, 125]
    assert storage.attributes["adr"] == [1246, 1250, 1254]
    assert 338 in alarm.attributes["adr"]  # PC1 failures / awarie PC1
    await hass.config_entries.async_unload(entry.entry_id)


async def test_thermostat_open_heats(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(152, (1300).to_bytes(2, "little", signed=True)))
    listener.feed(_response(1450, (1).to_bytes(2, "little")))  # open = heating
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", "p152_thermostat").state == STATE_OFF
    listener.feed(_response(152, (-500).to_bytes(2, "little", signed=True)))
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", "p152_thermostat").state == STATE_ON
    await hass.config_entries.async_unload(entry.entry_id)


async def test_last_data_to_the_second(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # Worked out once per data arrival: the same text until new data comes
    # Liczone raz na przyjście danych: ten sam tekst, dopóki nie przyjdą nowe dane
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(76, b"\x00\x00"))
    await hass.async_block_till_done()
    first = _state(hass, "sensor", "last_data")
    assert datetime.strptime(first.state, "%Y-%m-%d %H:%M:%S")
    entry.runtime_data.async_set_updated_data(frozenset())  # no new data / bez nowych danych
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "last_data").last_updated == first.last_updated
    await hass.config_entries.async_unload(entry.entry_id)


async def test_open_and_short_input_shown_as_given(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    # -50.0 / 130.0 °C (open / short circuit) are shown, not "unknown"; the sensor status
    # entities say why / pokazywane, a nie „nieznane”; dlaczego, mówią encje statusu czujnika
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(130, (-500).to_bytes(2, "little", signed=True)))  # T1 open
    listener.feed(_response(132, (1300).to_bytes(2, "little", signed=True)))  # T2 short
    await hass.async_block_till_done()
    assert float(_state(hass, "sensor", "p130").state) == -50.0
    assert float(_state(hass, "sensor", "p132").state) == 130.0
    await hass.config_entries.async_unload(entry.entry_id)


async def test_controller_clock_changes_once_a_minute(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(120, bytes([26, 12, 13, 6, 10, 15, 5, 0])))  # 2026-12-13 10:15:05
    await hass.async_block_till_done()
    first = _state(hass, "sensor", "controller_clock")
    assert first.state == "2026-12-13 10:15"
    listener.feed(_response(120, bytes([26, 12, 13, 6, 10, 15, 58, 0])))  # only seconds changed
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "controller_clock").last_reported == first.last_reported
    listener.feed(_response(120, bytes([26, 12, 13, 6, 10, 16, 2, 0])))
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "controller_clock").state == "2026-12-13 10:16"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_schedule_follows_controller_clock(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    # Heat storage: Mon-Fri off, Saturday 14:00-15:00, Sunday 00:00-01:00
    # Magazyn ciepła: Pn-Pt wyłączony, sobota 14:00-15:00, niedziela 00:00-01:00
    listener.feed(_response(1246, _u32(0, 1 << 14, 1)))
    listener.feed(_response(120, bytes([26, 12, 12, 5, 14, 5, 0, 0])))  # Saturday 14:05
    await hass.async_block_till_done()
    storage = _state(hass, "binary_sensor", "schedule_heat_storage")
    assert storage.state == STATE_ON
    assert storage.attributes["saturday"] == [14]
    assert storage.attributes["sunday"] == [0]
    listener.feed(_response(120, bytes([26, 12, 14, 0, 14, 5, 0, 0])))  # Monday 14:05
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", "schedule_heat_storage").state == STATE_OFF
    await hass.config_entries.async_unload(entry.entry_id)


async def test_program_mode_like_the_portal(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # "Tryb programu czasowego CWU" of the ekontrol portal: on-program 1084/1088/1092, comfort
    # program 1096/1100/1104 / jak w portalu: program włączenia i program komfortu
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(120, bytes([26, 12, 26, 5, 15, 27, 0, 0])))  # Saturday 15:27
    listener.feed(_response(1084, _u32(0, 0xFFFFFF, 0)))  # on all Saturday / cała sobota
    listener.feed(_response(1096, _u32(0, 0x3C000, 0)))  # comfort Saturday 14-18
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "schedule_mode_hot_water").state == "comfort"
    listener.feed(_response(120, bytes([26, 12, 26, 5, 19, 0, 0, 0])))  # Saturday 19:00
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "schedule_mode_hot_water").state == "eco"
    listener.feed(_response(120, bytes([26, 12, 27, 6, 19, 0, 0, 0])))  # Sunday: off
    await hass.async_block_till_done()
    assert _state(hass, "sensor", "schedule_mode_hot_water").state == "inactive"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_alarm_lists_active_bits(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    listener = entry.runtime_data.listener
    listener.feed(_response(418, _u32(1 << 9)))  # bootloader bit is not an alarm
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", "alarm").state == STATE_OFF
    listener.feed(_response(418, _u32(1 | 1 << 9)))
    await hass.async_block_till_done()
    alarm = _state(hass, "binary_sensor", "alarm")
    assert alarm.state == STATE_ON
    assert alarm.attributes["active"] == ["[S01] Hot water sensor failure (T1)"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_t15_contact_option(hass: HomeAssistant, port: int, send_capture) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port},
        options={CONF_TIMEOUT: 5, CONF_T15_CONTACT: True},
    )  # fmt: skip
    entry.add_to_hass(hass)
    await _setup(hass, entry)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_p158") is None
    await send_capture(port, entry.runtime_data.listener)
    assert _state(hass, "binary_sensor", "p158_contact").state == STATE_ON  # 130.0 = closed

    hass.config_entries.async_update_entry(
        entry, options={CONF_TIMEOUT: 5, CONF_T15_CONTACT: False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get_entity_id("binary_sensor", DOMAIN, f"{SERIAL}_p158_contact") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_p158") is not None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_reload_reuses_the_port(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    # The old socket must be closed before the new one binds (options change reloads)
    # Stare gniazdo musi się zamknąć, zanim nowe zajmie port (zmiana opcji przeładowuje)
    await _setup(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    await hass.config_entries.async_unload(entry.entry_id)


async def test_migration_enables_controller_clock(hass: HomeAssistant, port: int) -> None:
    # Version 0.2.0 (entry 1.1) created the controller time disabled
    # Wersja 0.2.0 (wpis 1.1) utworzyła czas sterownika jako wyłączony
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port}, version=1, minor_version=1,
        options={CONF_TIMEOUT: 5, CONF_T15_CONTACT: False},
    )  # fmt: skip
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    clock = registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_controller_clock", config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )  # fmt: skip
    await _setup(hass, entry)
    assert entry.minor_version == 3
    assert registry.async_get(clock.entity_id).disabled_by is None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_migration_enables_room_temperatures(hass: HomeAssistant, port: int) -> None:
    # Entry 1.2 created the CO1 room temperatures disabled; the user's choice stays
    # Wpis 1.2 utworzył temperatury pokojowe CO1 jako wyłączone; wybór użytkownika zostaje
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port}, version=1, minor_version=2,
        options={CONF_TIMEOUT: 5},
    )  # fmt: skip
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    comfort = registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_p1176", config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )  # fmt: skip
    eco = registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_p1178", config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )  # fmt: skip
    await _setup(hass, entry)
    assert entry.minor_version == 3
    assert registry.async_get(comfort.entity_id).disabled_by is None
    assert registry.async_get(eco.entity_id).disabled_by is er.RegistryEntryDisabler.USER
    await hass.config_entries.async_unload(entry.entry_id)


async def test_readded_device_enables_default_entities(hass: HomeAssistant, port: int) -> None:
    # Home Assistant remembers removed entities and restores "disabled by the integration"
    # when the device is added again; entities enabled by default must come back enabled
    # Home Assistant pamięta usunięte encje i przy ponownym dodaniu urządzenia przywraca
    # „wyłączona przez integrację”; encje domyślnie włączone muszą wrócić jako włączone
    registry = er.async_get(hass)
    old = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port}, version=1, minor_version=3,
        options={CONF_TIMEOUT: 5},
    )  # fmt: skip
    old.add_to_hass(hass)
    for key, disabled_by in (
        ("p1176", er.RegistryEntryDisabler.INTEGRATION),  # enabled by default now
        ("p1178", er.RegistryEntryDisabler.USER),  # the user's choice / wybór użytkownika
        ("p1180", er.RegistryEntryDisabler.INTEGRATION),  # disabled by default
    ):
        registry.async_get_or_create(
            "sensor", DOMAIN, f"{SERIAL}_{key}", config_entry=old, disabled_by=disabled_by
        )
    assert await hass.config_entries.async_remove(old.entry_id)

    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port}, version=1, minor_version=3,
        options={CONF_TIMEOUT: 5},
    )  # fmt: skip
    entry.add_to_hass(hass)
    await _setup(hass, entry)

    def disabled_by(key: str) -> er.RegistryEntryDisabler | None:
        return registry.async_get(_entity_id(hass, "sensor", key)).disabled_by  # type: ignore[union-attr]

    assert disabled_by("p1176") is None
    assert disabled_by("p1178") is er.RegistryEntryDisabler.USER
    assert disabled_by("p1180") is er.RegistryEntryDisabler.INTEGRATION
    # Home Assistant reloads the entry 30 s after enabling; then the entity has a state
    # Home Assistant przeładowuje wpis 30 s po włączeniu; wtedy encja ma stan
    assert hass.states.get(_entity_id(hass, "sensor", "p1176")) is None
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(_entity_id(hass, "sensor", "p1176")) is not None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_migration_keeps_user_choice(hass: HomeAssistant, port: int) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=SERIAL, data={"port": port}, version=1, minor_version=1,
        options={CONF_TIMEOUT: 5, CONF_T15_CONTACT: False},
    )  # fmt: skip
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    clock = registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_controller_clock", config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )  # fmt: skip
    await _setup(hass, entry)
    assert registry.async_get(clock.entity_id).disabled_by is er.RegistryEntryDisabler.USER
    await hass.config_entries.async_unload(entry.entry_id)


async def test_stale_entities_removed(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor", DOMAIN, f"{SERIAL}_dhw_temperature", config_entry=entry
    )  # a key from version 0.1.0 / klucz z wersji 0.1.0
    await _setup(hass, entry)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_dhw_temperature") is None
    await hass.config_entries.async_unload(entry.entry_id)
