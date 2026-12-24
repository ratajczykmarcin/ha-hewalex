"""Tests of GECO frame decoding and stream parsing / testy dekodowania ramek i parsera strumienia.

All hex frames below were captured on the real bus (2026-12-09), no private data.
Ramki hex poniżej nagrano na prawdziwej magistrali (2026-12-09), bez danych prywatnych.
"""

import pytest

from geco import (
    STATUS_ERROR,
    STATUS_OK,
    FrameError,
    FrameParser,
    Function,
    build_error_frame,
    build_frame,
    decode_frame,
    parse_frames,
)
from geco.crc import crc8_dvb_s2, crc16_xmodem

# ekontrol (phys 1 / log 1) asks the controller (phys 4 / log 2) for register 76
# ekontrol (fiz. 1 / log. 1) pyta sterownik (fiz. 4 / log. 2) o rejestr 76
REQ_76 = bytes.fromhex("6904018400000c0c02000100408000024c00f758")
RSP_76 = bytes.fromhex("6901048400000ee501000200508000024c000000d84f")
# Block 300 (outdoor unit) / blok 300 (jednostka zewnętrzna)
REQ_300 = bytes.fromhex("6904018400000c0c020001004080003c2c0132f7")
RSP_300 = bytes.fromhex(
    "69010484000048f9010002005080003c2c01fbffd9ff5302d7ff01000100010001009a015200dc003d"
    "00010039000100cb000000500000000000000000000000000000000000000000000000000083e8"
)
# ekontrol writes the Mon-Fri heat storage schedule (hours 01-23) and the controller confirms
# ekontrol zapisuje harmonogram magazynu ciepła Pn-Pt (godziny 01-23), sterownik potwierdza
WRITE_1246 = bytes.fromhex("69040184000010890200010060800004de04feffff009c4e")
ACK_1246 = bytes.fromhex("6901048400000c9a0100020070800004de042dc3")
# Controller rejects a write (status 0xC0, error code 9) / sterownik odrzuca zapis
WRITE_ERROR = bytes.fromhex("6901048400000a1b0100020070c000093938")
# Damaged ekontrol request seen on the bus (collision) / uszkodzone zapytanie ekontrol (kolizja)
DAMAGED = bytes.fromhex("408848000100408000024c00f758")
# Header with frame type 0x86 whose payload never arrived / nagłówek typu 0x86 bez payloadu
HEADER_0X86 = bytes.fromhex("690304860000025d")


def test_decode_read_request() -> None:
    frame = decode_frame(REQ_76)
    assert (frame.dst_phys, frame.src_phys) == (4, 1)
    assert (frame.dst_log, frame.src_log) == (2, 1)
    assert frame.function == Function.READ_REQUEST
    assert frame.status == STATUS_OK
    assert (frame.start, frame.count, frame.data) == (76, 2, b"")
    assert not frame.is_error
    assert frame.error_code is None


def test_decode_read_response() -> None:
    frame = decode_frame(RSP_76)
    assert (frame.dst_phys, frame.src_phys, frame.dst_log, frame.src_log) == (1, 4, 1, 2)
    assert frame.function == Function.READ_RESPONSE
    assert (frame.start, frame.count, frame.data, frame.end) == (76, 2, b"\x00\x00", 78)


def test_decode_block_300_response() -> None:
    frame = decode_frame(RSP_300)
    assert frame.start == 300
    assert frame.count == len(frame.data) == 60
    assert frame.end == 360
    # p300 = outdoor air temperature Ta, raw -5 -> -0.5 C / temperatura powietrza Ta
    assert int.from_bytes(frame.data[0:2], "little", signed=True) == -5


def test_decode_write_request_and_ack() -> None:
    write = decode_frame(WRITE_1246)
    assert write.function == Function.WRITE_REQUEST
    assert (write.start, write.count) == (1246, 4)
    # Bit 0 = hour 00-01 switched off / bit 0 = godzina 00-01 wyłączona
    assert int.from_bytes(write.data, "little") == 0x00FFFFFE

    ack = decode_frame(ACK_1246)
    assert ack.function == Function.WRITE_RESPONSE
    assert (ack.start, ack.count, ack.data) == (1246, 4, b"")
    assert not ack.is_error


def test_decode_write_error() -> None:
    frame = decode_frame(WRITE_ERROR)
    assert frame.function == Function.WRITE_RESPONSE
    assert frame.status == STATUS_ERROR
    assert frame.is_error
    assert frame.error_code == 9
    assert frame.start is None
    assert frame.end is None
    assert "ERROR code=9" in frame.describe()


def test_build_write_error_like_the_controller() -> None:
    # The simulator answers "busy" with exactly the controller's bytes
    # Symulator odpowiada „zajęty” dokładnie bajtami sterownika
    assert (
        build_error_frame(
            dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=Function.WRITE_RESPONSE, code=9
        )
        == WRITE_ERROR
    )


def test_decode_unknown_frame_type() -> None:
    # Type 0x86 with a 2-byte payload (CRC16 of empty data = 0x0000)
    # Typ 0x86 z 2-bajtowym payloadem (CRC16 pustych danych = 0x0000)
    raw = HEADER_0X86 + b"\x00\x00"
    frame = decode_frame(raw)
    assert frame.frame_type == 0x86
    assert frame.function is None
    assert "type=0x86" in frame.describe()


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (REQ_76[:5], "short"),
        (b"\x00" + REQ_76[1:], "start"),
        (REQ_76[:7] + b"\x00" + REQ_76[8:], "crc8"),
        (REQ_76[:-1], "length"),
        (REQ_76[:-1] + b"\x00", "crc16"),
    ],
)
def test_decode_invalid(raw: bytes, reason: str) -> None:
    with pytest.raises(FrameError) as err:
        decode_frame(raw)
    assert err.value.reason == reason


def test_decode_payload_too_short() -> None:
    payload = b"\x02\x00\x01\x00\x40\x80\x00"
    payload += crc16_xmodem(payload).to_bytes(2, "big")
    header = bytes([0x69, 4, 1, 0x84, 0, 0, len(payload)])
    with pytest.raises(FrameError) as err:
        decode_frame(header + bytes([crc8_dvb_s2(header)]) + payload)
    assert err.value.reason == "payload"


@pytest.mark.parametrize("raw", [REQ_76, RSP_76, REQ_300, RSP_300, WRITE_1246, ACK_1246])
def test_build_frame_round_trip(raw: bytes) -> None:
    frame = decode_frame(raw)
    rebuilt = build_frame(
        dst_phys=frame.dst_phys,
        src_phys=frame.src_phys,
        dst_log=frame.dst_log,
        src_log=frame.src_log,
        function=frame.function,
        start=frame.start,
        count=frame.count,
        data=frame.data,
        status=frame.status,
    )
    assert rebuilt == raw


def test_parser_glued_frames_and_junk() -> None:
    parser = FrameParser()
    frames = parser.feed(b"\x00\x11" + REQ_76 + RSP_76 + b"\x22")
    assert [f.raw for f in frames] == [REQ_76, RSP_76]
    assert parser.junk_bytes == 3
    assert parser.pending == 0


def test_parser_frame_split_between_chunks() -> None:
    parser = FrameParser()
    assert parser.feed(RSP_300[:30]) == []
    assert parser.pending == 30
    frames = parser.feed(RSP_300[30:])
    assert [f.raw for f in frames] == [RSP_300]
    assert parser.pending == 0


def test_parser_skips_corrupted_frame() -> None:
    parser = FrameParser()
    corrupted = RSP_300[:-1] + bytes([RSP_300[-1] ^ 0xFF])
    frames = parser.feed(corrupted + REQ_76)
    assert [f.raw for f in frames] == [REQ_76]
    assert parser.crc_errors == 1


def test_parser_start_byte_inside_data() -> None:
    # 0x69 and a fake header inside data must not break parsing
    # 0x69 i fałszywy nagłówek w danych nie mogą zepsuć parsowania
    data = bytes.fromhex("69040184000048") + bytes(5)
    frame = build_frame(
        dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=0x50, start=1000, count=12, data=data
    )
    frames, junk = parse_frames(b"\x69\x69" + frame)
    assert [f.raw for f in frames] == [frame]
    assert junk == 2


def test_parser_damaged_datagram() -> None:
    frames, junk = parse_frames(DAMAGED)
    assert frames == []
    assert junk == len(DAMAGED)


def test_parser_recovers_after_incomplete_header() -> None:
    # A valid header promising 72 B whose payload never comes (like the 0x86 case),
    # followed by normal frames: nothing after it may be lost.
    # Poprawny nagłówek zapowiadający 72 B, których nie ma (jak w przypadku 0x86),
    # a po nim zwykłe ramki: nic z tego, co przyszło potem, nie może zginąć.
    parser = FrameParser()
    out = parser.feed(RSP_300[:8])
    out += parser.feed(REQ_76)
    out += parser.feed(RSP_76)
    out += parser.feed(RSP_300)
    assert [f.raw for f in out] == [REQ_76, RSP_76, RSP_300]


def test_parser_header_0x86_then_frame() -> None:
    parser = FrameParser()
    out = parser.feed(HEADER_0X86) + parser.feed(REQ_76)
    assert [f.raw for f in out] == [REQ_76]


def test_parser_flush_and_limit() -> None:
    parser = FrameParser()
    parser.feed(RSP_300[:10])
    parser.flush()
    assert parser.pending == 0
    assert parser.junk_bytes == 10
    parser.feed(bytes(2000))
    assert parser.pending == 0
