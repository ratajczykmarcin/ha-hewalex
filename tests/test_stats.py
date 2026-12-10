"""Tests of BusStats / testy BusStats."""

from __future__ import annotations

import pytest

from geco import BusStats, build_frame, crc8_dvb_s2, decode_frame
from geco.frame import Frame


def _request(start: int = 100, count: int = 60, src: int = 1) -> Frame:
    return decode_frame(
        build_frame(
            dst_phys=4, src_phys=src, dst_log=2, src_log=src, function=0x40,
            start=start, count=count,
        )
    )  # fmt: skip


def _response(start: int = 100, count: int = 2, dst: int = 1) -> Frame:
    return decode_frame(
        build_frame(
            dst_phys=dst, src_phys=4, dst_log=dst, src_log=2, function=0x50,
            start=start, count=count, data=bytes(count),
        )
    )  # fmt: skip


WRITE_ERROR = decode_frame(bytes.fromhex("6901048400000a1b0100020070c000093938"))


def _unknown_type() -> Frame:
    # NAK-like header with type 0x86 seen once on 2026-12-09, payload = CRC16 of nothing
    # Nagłówek typu 0x86 (jak NAK z 2026-12-09), payload = CRC16 z pustych danych
    header = bytes([0x69, 0x03, 0x04, 0x86, 0x00, 0x00, 0x02])
    return decode_frame(header + bytes([crc8_dvb_s2(header)]) + b"\x00\x00")


def test_request_and_response() -> None:
    stats = BusStats()
    stats.add_frame(_request(), 0.0)
    stats.add_frame(_response(), 0.03)
    stats.add_frame(_request(160, 56), 0.3)
    assert stats.frames == 3
    assert stats.requests_by_src == {1: 2}
    assert stats.responses_by_dst == {1: 1}
    assert stats.repeated_requests == 0
    assert stats.unanswered_requests == 0
    assert stats.last_frame_at == 0.3


def test_repeat_after_answer_counts() -> None:
    # ekontrol repeats although the converter saw the response (collision at ekontrol)
    # ekontrol powtarza, choć konwerter widział odpowiedź (kolizja po stronie ekontrol)
    stats = BusStats()
    stats.add_frame(_request(76, 2), 0.0)
    stats.add_frame(_response(76, 2), 0.01)
    stats.add_frame(_request(76, 2), 0.41)
    assert stats.repeated_requests == 1
    assert stats.unanswered_requests == 0


def test_regular_poll_is_not_a_repeat() -> None:
    stats = BusStats()
    for second in (0.0, 3.1, 6.2):
        stats.add_frame(_request(76, 2), second)
        stats.add_frame(_response(76, 2), second + 0.01)
    assert stats.repeated_requests == 0


def test_unanswered_request() -> None:
    stats = BusStats()
    stats.add_frame(_request(76, 2), 0.0)
    stats.add_frame(_request(76, 2), 0.4)  # no response, retry / brak odpowiedzi, ponowienie
    stats.add_frame(_response(76, 2), 0.41)
    stats.add_frame(_request(100, 60), 3.0)
    assert stats.unanswered_requests == 1
    assert stats.repeated_requests == 1


def test_response_to_another_client_does_not_answer_ekontrol() -> None:
    stats = BusStats()
    stats.add_frame(_request(100, 60), 0.0)
    stats.add_frame(_response(100, 60, dst=3), 0.02)  # Node-RED's answer / odpowiedź do Node-RED
    stats.add_frame(_request(160, 56), 0.3)
    assert stats.unanswered_requests == 1
    assert stats.responses_by_dst == {3: 1}


def test_error_response_answers_and_counts() -> None:
    stats = BusStats()
    write = decode_frame(
        build_frame(
            dst_phys=4, src_phys=1, dst_log=2, src_log=1, function=0x60,
            start=1250, count=4, data=bytes(4),
        )
    )  # fmt: skip
    stats.add_frame(write, 0.0)
    stats.add_frame(WRITE_ERROR, 0.02)
    stats.add_frame(write, 0.42)
    assert stats.error_responses == 1
    assert stats.unanswered_requests == 0
    assert stats.repeated_requests == 1


def test_unknown_frame_type() -> None:
    stats = BusStats()
    stats.add_frame(_unknown_type(), 1.0)
    assert stats.unknown_type_frames == 1
    assert stats.frames == 1
    assert stats.blocks == {}


def test_block_timing() -> None:
    stats = BusStats()
    for second in (0.0, 56.5, 113.4):
        stats.add_frame(_request(), second)
    timing = stats.blocks[(1, 4, 0x40, 100, 60)]
    assert timing.count == 3
    assert timing.min_interval == pytest.approx(56.5)
    assert timing.max_interval == pytest.approx(56.9)
    assert timing.avg_interval == pytest.approx(56.7)


def test_as_dict() -> None:
    stats = BusStats()
    stats.add_datagram(20, 10.0)
    stats.add_frame(_request(), 10.0)
    stats.add_datagram(22, 12.0)
    stats.add_frame(_response(), 12.0)
    data = stats.as_dict(now=15.0)
    assert data["elapsed_s"] == 2.0
    assert data["datagrams"] == 2
    assert data["bytes"] == 42
    assert data["requests_by_src"] == {1: 1}
    assert data["responses_by_dst"] == {1: 1}
    assert data["seconds_since_last_frame"] == 3.0
