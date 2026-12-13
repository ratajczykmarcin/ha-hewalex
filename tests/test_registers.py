"""Consistency tests of the PCCO register map / testy spójności mapy rejestrów PCCO."""

import itertools

import pytest

from geco.registers import (
    PCCO_REGISTERS,
    REGISTERS_BY_ADDRESS,
    Kind,
    RegType,
    format_version,
)


def test_addresses_unique_and_sorted() -> None:
    addresses = [reg.address for reg in PCCO_REGISTERS]
    assert addresses == sorted(addresses)
    assert len(addresses) == len(set(addresses)) == len(REGISTERS_BY_ADDRESS)


def test_registers_do_not_overlap() -> None:
    for prev, cur in itertools.pairwise(PCCO_REGISTERS):
        assert prev.end <= cur.address, f"r{prev.address} overlaps r{cur.address}"


def test_kind_specific_fields() -> None:
    for reg in PCCO_REGISTERS:
        if reg.kind is Kind.ENUM:
            assert reg.options, reg.address
        if reg.kind is Kind.BITS:
            assert reg.bits, reg.address
            assert len(reg.bits) <= reg.size * 8, reg.address
        if reg.kind is Kind.SCHEDULE:
            assert reg.type is RegType.U32, reg.address
        assert reg.name.strip() == reg.name and reg.name, reg.address
        assert "<" not in reg.name and "&" not in reg.name, reg.address


@pytest.mark.parametrize(
    ("address", "scale"),
    [(1022, 0.1), (1026, 0.1), (1048, 0.1), (1060, 0.1), (1286, 1.0), (1192, 1.0), (130, 0.1)],
)
def test_confirmed_scales(address: int, scale: float) -> None:
    # Scales confirmed by the user / skale potwierdzone przez użytkownika
    assert REGISTERS_BY_ADDRESS[address].scale == scale


def test_corrected_types() -> None:
    assert REGISTERS_BY_ADDRESS[196].type is RegType.U32
    assert REGISTERS_BY_ADDRESS[208].type is RegType.U32
    assert REGISTERS_BY_ADDRESS[200].type is RegType.U8
    assert REGISTERS_BY_ADDRESS[1082].type is RegType.I16
    assert REGISTERS_BY_ADDRESS[330].kind is Kind.NUMBER


def test_raw_and_scaled_values() -> None:
    temp = REGISTERS_BY_ADDRESS[300]  # PC1 Ta
    assert temp.raw_from(b"\xfb\xff") == -5
    assert temp.value_from_raw(-5) == -0.5
    schedule = REGISTERS_BY_ADDRESS[1246]
    assert schedule.raw_from(bytes.fromhex("feffff00")) == 0x00FFFFFE
    with pytest.raises(ValueError):
        temp.raw_from(b"\x00")


@pytest.mark.parametrize(
    ("raw", "text"),
    [(0x7502, "2u"), (0x6103, "3a"), (2, "2"), (0x0328, "808"), (0, "0")],
)
def test_format_version(raw: int, text: str) -> None:
    # Software 0x7502 is "2u" in the ekontrol portal / oprogramowanie 0x7502 to w portalu „2u”
    assert format_version(raw) == text
