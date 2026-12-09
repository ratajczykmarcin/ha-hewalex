"""Tests of GECO checksums / testy sum kontrolnych GECO."""

from geco import crc8_dvb_s2, crc16_xmodem


def test_crc8_dvb_s2_check_value() -> None:
    # Standard catalogue check value for "123456789"
    # Standardowa wartość kontrolna z katalogu CRC dla "123456789"
    assert crc8_dvb_s2(b"123456789") == 0xBC


def test_crc16_xmodem_check_value() -> None:
    assert crc16_xmodem(b"123456789") == 0x31C3


def test_crc8_real_headers() -> None:
    # Headers captured on the bus / nagłówki nagrane na magistrali
    assert crc8_dvb_s2(bytes.fromhex("6904018400000c")) == 0x0C
    assert crc8_dvb_s2(bytes.fromhex("6901048400000e")) == 0xE5
    assert crc8_dvb_s2(bytes.fromhex("69010484000048")) == 0xF9


def test_crc16_real_payload() -> None:
    # ekontrol read request for register 76 / zapytanie ekontrol o rejestr 76
    assert crc16_xmodem(bytes.fromhex("02000100408000024c00")) == 0xF758


def test_crc_empty() -> None:
    assert crc8_dvb_s2(b"") == 0
    assert crc16_xmodem(b"") == 0
