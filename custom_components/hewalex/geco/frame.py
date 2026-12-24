"""Hewalex GECO frame decoding, encoding and stream parsing.

Dekodowanie, kodowanie i parsowanie strumienia ramek Hewalex GECO.

Frame layout / budowa ramki::

    header / nagłówek (8 B)
      0     0x69 start byte / bajt startu
      1     destination physical address / adres fizyczny odbiorcy
      2     source physical address / adres fizyczny nadawcy
      3     frame type: 0x84 normal, 0x86 seen once (link-level NAK?)
            typ ramki: 0x84 zwykła, 0x86 widziana raz (NAK warstwy łącza?)
      4-5   0x00 0x00
      6     payload length incl. CRC16 / długość payloadu razem z CRC16
      7     CRC-8/DVB-S2 of bytes 0-6 / CRC8 bajtów 0-6
    payload (offsets relative to the payload / przesunięcia względem payloadu)
      0-1   destination logical address, LE / adres logiczny odbiorcy
      2-3   source logical address, LE / adres logiczny nadawcy
      4     function: 0x40 read, 0x50 read response, 0x60 write, 0x70 write response
            funkcja: 0x40 odczyt, 0x50 odpowiedź, 0x60 zapis, 0x70 potwierdzenie zapisu
      5     status: 0x80 OK, 0xC0 error / status: 0x80 OK, 0xC0 błąd
      6     0x00 (meaning unknown / znaczenie nieznane)
      7     byte count, or error code in error frames / liczba bajtów albo kod błędu
      8-9   start register, LE (absent in error frames) / rejestr początkowy (brak w ramce błędu)
      10..  data / dane
      last 2  CRC-16/XMODEM of the payload without CRC, big-endian
              CRC-16/XMODEM payloadu bez CRC, big-endian

Registers are byte addresses: data byte k belongs to register start + k.
Rejestry to adresy bajtów: bajt danych k należy do rejestru start + k.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from .crc import crc8_dvb_s2, crc16_xmodem

FRAME_START = 0x69
HEADER_LEN = 8
FRAME_TYPE_NORMAL = 0x84
STATUS_OK = 0x80
STATUS_ERROR = 0xC0
# Error flag inside the status byte (0x80 -> 0xC0) / flaga błędu w bajcie statusu
_STATUS_ERROR_FLAG = 0x40
# Payload without start/data: 8 B + CRC16 (error frames)
# Payload bez adresu i danych: 8 B + CRC16 (ramki błędu)
PAYLOAD_MIN_LEN = 10
# Payload with start register, without data / payload z rejestrem początkowym, bez danych
PAYLOAD_WITH_START_LEN = 12
# Pending bytes kept while waiting for the rest of a frame / bajty trzymane w oczekiwaniu na resztę
_MAX_PENDING = 1024


class Function(IntEnum):
    """GECO function codes / kody funkcji GECO."""

    READ_REQUEST = 0x40
    READ_RESPONSE = 0x50
    WRITE_REQUEST = 0x60
    WRITE_RESPONSE = 0x70


class FrameError(ValueError):
    """Raised for bytes that are not a valid frame / bajty nie są poprawną ramką.

    ``reason`` is one of / ``reason`` to jedno z: short, start, crc8, length, crc16, payload.
    """

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Frame:
    """One decoded GECO frame / jedna zdekodowana ramka GECO."""

    raw: bytes
    dst_phys: int
    src_phys: int
    frame_type: int
    dst_log: int | None = None
    src_log: int | None = None
    function: int | None = None
    status: int | None = None
    count: int | None = None
    start: int | None = None
    data: bytes = b""

    @property
    def payload(self) -> bytes:
        """Payload including CRC16 / payload razem z CRC16."""
        return self.raw[HEADER_LEN:]

    @property
    def is_error(self) -> bool:
        """True for error responses (status 0xC0) / prawda dla odpowiedzi z błędem."""
        return self.status is not None and bool(self.status & _STATUS_ERROR_FLAG)

    @property
    def error_code(self) -> int | None:
        """Error code of an error response / kod błędu odpowiedzi z błędem."""
        return self.count if self.is_error else None

    @property
    def end(self) -> int | None:
        """First register after the data / pierwszy rejestr za danymi."""
        return None if self.start is None else self.start + len(self.data)

    def describe(self) -> str:
        """Short human readable description / krótki opis czytelny dla człowieka."""
        if self.function is None:
            return (
                f"{self.src_phys}->{self.dst_phys} type=0x{self.frame_type:02X} "
                f"payload={self.payload.hex(' ')}"
            )
        try:
            name = Function(self.function).name
        except ValueError:
            name = f"0x{self.function:02X}"
        text = f"{self.src_phys}/{self.src_log} -> {self.dst_phys}/{self.dst_log} {name}"
        if self.is_error:
            return f"{text} ERROR code={self.error_code}"
        return f"{text} start={self.start} count={self.count} data={len(self.data)}B"


def decode_frame(raw: bytes) -> Frame:
    """Decode one complete frame, raise FrameError if it is not valid.

    Dekoduje jedną kompletną ramkę; zgłasza FrameError, jeśli nie jest poprawna.
    """
    raw = bytes(raw)
    if len(raw) < HEADER_LEN:
        raise FrameError("short", "frame shorter than header / ramka krótsza niż nagłówek")
    if raw[0] != FRAME_START:
        raise FrameError("start", "missing start byte 0x69 / brak bajtu startu 0x69")
    if crc8_dvb_s2(raw[:7]) != raw[7]:
        raise FrameError("crc8", "header CRC8 mismatch / błędne CRC8 nagłówka")
    if len(raw) != HEADER_LEN + raw[6]:
        raise FrameError("length", "length does not match header / długość niezgodna z nagłówkiem")

    payload = raw[HEADER_LEN:]
    if len(payload) >= 2 and crc16_xmodem(payload[:-2]) != int.from_bytes(payload[-2:], "big"):
        raise FrameError("crc16", "payload CRC16 mismatch / błędne CRC16 payloadu")

    dst_phys, src_phys, frame_type = raw[1], raw[2], raw[3]
    if frame_type != FRAME_TYPE_NORMAL:
        # Unknown frame type: keep only the header fields
        # Nieznany typ ramki: zostawiamy tylko pola nagłówka
        return Frame(raw=raw, dst_phys=dst_phys, src_phys=src_phys, frame_type=frame_type)

    if len(payload) < PAYLOAD_MIN_LEN or len(payload) == PAYLOAD_MIN_LEN + 1:
        raise FrameError("payload", "payload too short / payload za krótki")

    start = None
    data = b""
    if len(payload) >= PAYLOAD_WITH_START_LEN:
        start = payload[8] | payload[9] << 8
        data = payload[10:-2]
    return Frame(
        raw=raw,
        dst_phys=dst_phys,
        src_phys=src_phys,
        frame_type=frame_type,
        dst_log=payload[0] | payload[1] << 8,
        src_log=payload[2] | payload[3] << 8,
        function=payload[4],
        status=payload[5],
        count=payload[7],
        start=start,
        data=data,
    )


def build_frame(
    *,
    dst_phys: int,
    src_phys: int,
    dst_log: int,
    src_log: int,
    function: int,
    start: int,
    count: int,
    data: bytes = b"",
    status: int = STATUS_OK,
) -> bytes:
    """Build a complete frame / buduje kompletną ramkę.

    The integration sends frames only in modes the user turned on (polling, writing settings).
    Integracja wysyła ramki tylko w trybach włączonych przez użytkownika (odpytywanie, zapis).
    """
    payload = bytes(
        [
            dst_log & 0xFF,
            dst_log >> 8,
            src_log & 0xFF,
            src_log >> 8,
            function,
            status,
            0x00,
            count,
            start & 0xFF,
            start >> 8,
        ]
    ) + bytes(data)
    crc16 = crc16_xmodem(payload)
    payload += crc16.to_bytes(2, "big")
    header = bytes([FRAME_START, dst_phys, src_phys, FRAME_TYPE_NORMAL, 0x00, 0x00, len(payload)])
    return header + bytes([crc8_dvb_s2(header)]) + payload


def build_error_frame(
    *,
    dst_phys: int,
    src_phys: int,
    dst_log: int,
    src_log: int,
    function: int,
    code: int,
) -> bytes:
    """Build an error answer (status 0xC0, no start, no data), as the controller sends.

    Buduje odpowiedź z błędem (status 0xC0, bez adresu i danych), jak wysyła ją sterownik.

    Seen on 2026-12-09: code 9 to a write that came right after another write (busy).
    Widziana 2026-12-09: kod 9 na zapis tuż po innym zapisie (zajęty).
    """
    addresses = [dst_log & 0xFF, dst_log >> 8, src_log & 0xFF, src_log >> 8]
    payload = bytes([*addresses, function, STATUS_ERROR, 0x00, code])
    payload += crc16_xmodem(payload).to_bytes(2, "big")
    header = bytes([FRAME_START, dst_phys, src_phys, FRAME_TYPE_NORMAL, 0x00, 0x00, len(payload)])
    return header + bytes([crc8_dvb_s2(header)]) + payload


class FrameParser:
    """Incremental parser for a byte stream or a sequence of datagrams.

    Przyrostowy parser strumienia bajtów albo kolejnych datagramów.

    Handles several frames in one chunk (the converter sometimes glues them), garbage
    between frames and frames split between chunks. Resynchronizes on the next 0x69.
    Obsługuje kilka ramek w jednym kawałku (konwerter czasem je skleja), śmieci między
    ramkami i ramki podzielone między kawałki. Synchronizuje się na kolejnym 0x69.
    """

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.frames = 0
        self.junk_bytes = 0
        self.crc_errors = 0

    @property
    def pending(self) -> int:
        """Bytes waiting for the rest of a frame / bajty czekające na resztę ramki."""
        return len(self._buffer)

    def flush(self) -> None:
        """Drop pending bytes, e.g. after a pause on the bus.

        Odrzuca oczekujące bajty, np. po przerwie na magistrali.
        """
        self.junk_bytes += len(self._buffer)
        self._buffer.clear()

    def feed(self, chunk: bytes) -> list[Frame]:
        """Add bytes and return all complete valid frames.

        Dodaje bajty i zwraca wszystkie kompletne, poprawne ramki.
        """
        self._buffer += chunk
        buf = self._buffer
        frames: list[Frame] = []
        pos = 0
        while True:
            found = buf.find(FRAME_START, pos)
            if found < 0:
                self.junk_bytes += len(buf) - pos
                pos = len(buf)
                break
            self.junk_bytes += found - pos
            pos = found
            if len(buf) - pos < HEADER_LEN:
                break  # wait for the rest of the header / czekamy na resztę nagłówka
            if crc8_dvb_s2(buf[pos : pos + 7]) != buf[pos + 7]:
                # 0x69 was a data byte, not a frame start / 0x69 było bajtem danych
                self.junk_bytes += 1
                pos += 1
                continue
            total = HEADER_LEN + buf[pos + 6]
            if len(buf) - pos < total:
                break  # wait for the rest of the frame / czekamy na resztę ramki
            try:
                frame = decode_frame(bytes(buf[pos : pos + total]))
            except FrameError as err:
                if err.reason == "crc16":
                    self.crc_errors += 1
                self.junk_bytes += 1
                pos += 1
                continue
            frames.append(frame)
            self.frames += 1
            pos += total
        del buf[:pos]
        if len(buf) > _MAX_PENDING:
            # Never grow without limit / bufor nie może rosnąć bez końca
            self.junk_bytes += len(buf)
            buf.clear()
        return frames


def parse_frames(chunk: bytes) -> tuple[list[Frame], int]:
    """Parse one self-contained chunk; return (frames, bytes outside frames).

    Parsuje jeden samodzielny kawałek; zwraca (ramki, bajty poza ramkami).
    """
    parser = FrameParser()
    frames = parser.feed(chunk)
    parser.flush()
    return frames, parser.junk_bytes
