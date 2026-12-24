"""Tests of the Node-RED-style entity attributes / testy atrybutów encji jak w Node-RED."""

from __future__ import annotations

from custom_components.hewalex.attributes import (
    STATIC_ATTRIBUTES,
    multiplier,
    register_attributes,
    registers_attributes,
)
from custom_components.hewalex.geco.limits import LIMITS
from custom_components.hewalex.geco.registers import REGISTERS_BY_ADDRESS as REGISTERS
from custom_components.hewalex.sensor import HewalexRegisterSensor


def test_setting_has_its_range() -> None:
    # Like the old Node-RED object of p1072, from the corrected list and the portal's range
    # Jak dawny obiekt p1072 z Node-RED, z poprawionej listy i zakresu z portalu
    assert register_attributes(REGISTERS[1072], 450) == {
        "value": 45.0,
        "raw_value": 450,  # as read from the register / jak odczytana z rejestru
        "adr": 1072,
        "name": "Temperatura zadana dla CWU tryb ekonomiczny",
        "action": "r/w",
        "b": 2,
        "multiplier": 10,
        "unit": "°C",
        "min": 10,
        "max": 65,  # the panel's range, not the portal's 75 (user 2026-12-24) / zakres panelu
        "step": 1,
    }


def test_read_only_register_has_no_range() -> None:
    attributes = register_attributes(REGISTERS[300], 75)  # air inlet Ta / wlot powietrza
    assert (attributes["value"], attributes["raw_value"]) == (7.5, 75)
    assert attributes["action"] == "r"
    assert not {"min", "max", "step"} & attributes.keys()


def test_named_values_and_bits() -> None:
    controller = register_attributes(REGISTERS[128], 2)
    assert controller["form_array"] == ["nieznany", "standby", "normalna praca", "praca ręczna"]
    # Values 0, 1, 4: a list would hide which text belongs to which value
    # Wartości 0, 1, 4: lista ukryłaby, który tekst należy do której wartości
    assert register_attributes(REGISTERS[308], 1)["form_array"] == {
        "0": "niepewny", "1": "OK", "4": "awaria",
    }  # fmt: skip
    algorithm = register_attributes(REGISTERS[196], 1)
    assert algorithm["b"] == 4
    assert algorithm["array_bits_text"][:2] == ["grzanie CO", "grzanie CWU"]


def test_multiplier_like_node_red() -> None:
    assert (multiplier(1.0), multiplier(0.1), multiplier(0.01)) == (1, 10, 100)


def test_several_registers() -> None:
    clock = [REGISTERS[a] for a in (120, 121, 122, 124, 125)]
    attributes = registers_attributes(clock, [26, 12, 9, 21, 47])
    assert attributes["adr"] == [120, 121, 122, 124, 125]
    assert attributes["value"] == attributes["raw_value"] == [26, 12, 9, 21, 47]
    assert attributes["b"] == 1  # the same for all: once / wspólne: raz
    assert len(attributes["name"]) == 5


def test_unknown_register() -> None:
    attributes = register_attributes(REGISTERS[1072], None)
    assert (attributes["value"], attributes["raw_value"]) == (None, None)


def test_limits_only_for_settings() -> None:
    assert all(REGISTERS[address].writable for address in LIMITS)
    assert all(minimum <= maximum for minimum, maximum, _step in LIMITS.values())


def test_register_details_not_in_history() -> None:
    # Fixed details are not stored with every state / stały opis nie trafia do historii
    combined = HewalexRegisterSensor._Entity__combined_unrecorded_attributes  # type: ignore[attr-defined]
    assert combined >= STATIC_ATTRIBUTES
    assert "value" not in combined
