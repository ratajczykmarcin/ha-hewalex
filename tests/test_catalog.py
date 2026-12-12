"""The entity catalog matches the register map and the translation files.

Katalog encji zgadza się z mapą rejestrów i plikami tłumaczeń.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from geco.registers import PCCO_REGISTERS, Kind
from gen_translations import INTEGRATION, LANGUAGES, load_catalog, updated

catalog = load_catalog()
REGISTERS = {register.address: register for register in PCCO_REGISTERS}
KEY_RE = re.compile(r"^[a-z0-9_]+$")


def test_every_register_has_exactly_one_spec() -> None:
    assert set(catalog.SPECS) == set(REGISTERS)


@pytest.mark.parametrize("address", sorted(REGISTERS))
def test_spec_fits_register(address: int) -> None:
    spec, register = catalog.SPECS[address], REGISTERS[address]
    if register.kind in (Kind.BITS, Kind.SCHEDULE):
        assert spec.platform == catalog.HIDDEN  # shown by bit and schedule entities
    if register.kind is Kind.ENUM and spec.platform == catalog.SENSOR:
        assert spec.states, "enum register needs a state set / enum potrzebuje stanów"
        assert set(register.options) <= set(catalog.STATE_SETS[spec.states])
    if register.kind is Kind.ENUM and spec.platform == catalog.BINARY:
        assert set(register.options) == {0, 1}
    if spec.states:
        assert register.kind is Kind.ENUM
    if spec.platform != catalog.HIDDEN:
        assert spec.en and spec.pl


def test_bits_match_registers() -> None:
    bit_registers = {a for a, r in REGISTERS.items() if r.kind is Kind.BITS}
    assert set(catalog.BITS) == bit_registers
    for address, group in catalog.BITS.items():
        assert len(group.bits) == len(REGISTERS[address].bits), address


def test_schedules_cover_all_schedule_registers() -> None:
    used = [address for schedule in catalog.SCHEDULES for address in schedule.registers]
    assert len(used) == len(set(used))
    assert set(used) == {a for a, r in REGISTERS.items() if r.kind is Kind.SCHEDULE}
    assert all(len(schedule.registers) in (1, 3) for schedule in catalog.SCHEDULES)


def test_state_keys_are_valid() -> None:
    for states in catalog.STATE_SETS.values():
        keys = [key for key, _en, _pl in states.values()]
        assert len(keys) == len(set(keys))
        assert all(KEY_RE.match(key) for key in keys), keys
    assert all(KEY_RE.match(key) for key in catalog.OPERATING_STATES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_names_are_unique(language: str) -> None:
    for platform, entries in catalog.translations(language).items():
        names = Counter(entry["name"] for entry in entries.values())
        assert [name for name, count in names.items() if count > 1] == [], platform


def test_languages_have_the_same_keys() -> None:
    def keys(node: object, prefix: str = "") -> set[str]:
        if not isinstance(node, dict):
            return {prefix}
        return set().union(*(keys(value, f"{prefix}.{key}") for key, value in node.items()))

    documents = [
        json.loads((INTEGRATION / "translations" / f"{language}.json").read_text("utf-8"))
        for language in LANGUAGES
    ]
    assert keys(documents[0]) == keys(documents[1])


@pytest.mark.parametrize("language", LANGUAGES)
def test_translation_files_are_up_to_date(language: str) -> None:
    _path, current, new = updated(language, catalog)
    assert current == new, "run / uruchom: tools/gen_translations.py"
