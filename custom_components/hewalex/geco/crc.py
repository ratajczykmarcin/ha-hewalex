"""Checksums used by the Hewalex GECO protocol.

Sumy kontrolne używane w protokole Hewalex GECO.

- Header / nagłówek: CRC-8/DVB-S2 (poly 0xD5, init 0x00) over bytes 0-6.
- Payload: CRC-16/XMODEM (poly 0x1021, init 0x0000), stored big-endian at the end of the frame.
  CRC-16/XMODEM, zapisywane big-endian na końcu ramki.
"""

from __future__ import annotations


def crc8_dvb_s2(data: bytes) -> int:
    """Return CRC-8/DVB-S2 of data / zwraca CRC-8/DVB-S2 danych."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0xD5) if crc & 0x80 else (crc << 1)
            crc &= 0xFF
    return crc


def crc16_xmodem(data: bytes) -> int:
    """Return CRC-16/XMODEM of data / zwraca CRC-16/XMODEM danych."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc
