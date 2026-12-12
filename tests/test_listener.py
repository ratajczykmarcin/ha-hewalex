"""Tests of GecoListener: direct feeding and real UDP on localhost with tools/replay.py.

Testy GecoListener: bezpośrednie podawanie danych i prawdziwe UDP na localhost z tools/replay.py.
"""

from __future__ import annotations

import asyncio
import logging
import socket
from pathlib import Path

import pytest

from geco import FrameParser, GecoListener, RegisterStore, build_frame
from replay import load_records, replay

FIXTURE = Path(__file__).parent / "fixtures" / "capture_20261209_cwu_change.jsonl"
RSP_76 = bytes.fromhex("6901048400000ee501000200508000024c000000d84f")
REQ_76 = bytes.fromhex("6904018400000c0c02000100408000024c00f758")
CONVERTER = ("192.168.1.10", 4196)


class FakeClock:
    """Manually advanced clock / zegar przestawiany ręcznie."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _response(start: int, data: bytes) -> bytes:
    return build_frame(
        dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=0x50,
        start=start, count=len(data), data=data,
    )  # fmt: skip


@pytest.fixture(scope="module")
def records() -> list[tuple[float, bytes]]:
    return load_records(FIXTURE)


@pytest.fixture(scope="module")
def expected(records: list[tuple[float, bytes]]) -> dict[int, int | float]:
    """Values from feeding the store directly / wartości z bezpośredniego zasilenia magazynu."""
    store, parser = RegisterStore(), FrameParser()
    for stamp, data in records:
        for frame in parser.feed(data):
            store.apply(frame, stamp)
    return store.values()


def test_feed_fixture(records: list[tuple[float, bytes]], expected: dict) -> None:
    clock = FakeClock()
    updates: list[set[int]] = []
    listener = GecoListener(on_update=updates.append, clock=clock)
    for stamp, data in records:
        clock.now = stamp
        listener.feed(data, CONVERTER)
    assert listener.store.values() == expected
    assert all(updates)  # never called with an empty set / nigdy z pustym zbiorem
    assert {1072} <= set().union(*updates)
    stats = listener.stats
    assert stats.datagrams == len(records)
    assert stats.crc_errors == 0
    # Fixture was recorded while Node-RED was transmitting: collisions and its responses
    # Dane nagrano, gdy nadawał Node-RED: kolizje i odpowiedzi do niego
    assert stats.repeated_requests > 0
    assert stats.responses_by_dst[3] > 0
    assert listener.seconds_since_data(records[-1][0] + 5) == pytest.approx(5, abs=1)


def test_feed_returns_changes_and_calls_back_once_per_datagram() -> None:
    updates: list[set[int]] = []
    listener = GecoListener(on_update=updates.append, clock=FakeClock())
    assert listener.feed(REQ_76 + RSP_76) == {76}  # glued datagram / sklejony datagram
    assert listener.feed(RSP_76) == set()  # no change / bez zmian
    assert updates == [{76}]
    assert listener.stats.frames == 3


def test_source_filter() -> None:
    listener = GecoListener(source_host="192.168.1.10", clock=FakeClock())
    assert listener.feed(RSP_76, ("192.168.1.99", 4196)) == set()
    assert listener.stats.ignored_datagrams == 1
    assert listener.stats.datagrams == 0
    assert listener.feed(RSP_76, CONVERTER) == {76}


def test_frame_split_between_datagrams() -> None:
    clock = FakeClock()
    listener = GecoListener(clock=clock)
    listener.feed(RSP_76[:10])
    clock.now = 0.01
    assert listener.feed(RSP_76[10:]) == {76}
    assert listener.stats.junk_bytes == 0


def test_unfinished_frame_dropped_after_pause() -> None:
    clock = FakeClock()
    listener = GecoListener(clock=clock)
    listener.feed(RSP_76[:10])
    clock.now = 1.0
    frame = _response(76, b"\x01\x00")
    assert listener.feed(frame) == {76}
    assert listener.store.value(76) == 1
    assert listener.stats.junk_bytes == 10
    assert listener.stats.crc_errors == 0


def test_callback_error_does_not_stop_listener(caplog: pytest.LogCaptureFixture) -> None:
    def broken(_changed: set[int]) -> None:
        raise ValueError("boom")

    listener = GecoListener(on_update=broken, clock=FakeClock())
    with caplog.at_level(logging.ERROR):
        assert listener.feed(RSP_76) == {76}
    assert "callback" in caplog.text
    assert listener.feed(_response(76, b"\x02\x00")) == {76}


def test_seconds_since_data() -> None:
    clock = FakeClock()
    listener = GecoListener(clock=clock)
    assert listener.seconds_since_data() is None
    clock.now = 10.0
    listener.feed(REQ_76)  # a request is not controller data / zapytanie to nie dane sterownika
    assert listener.seconds_since_data() is None
    listener.feed(RSP_76)
    clock.now = 70.0
    assert listener.seconds_since_data() == 60.0


async def _wait_for(condition, timeout: float = 5.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not condition():
        if loop.time() > deadline:
            raise TimeoutError
        await asyncio.sleep(0.01)


def test_udp_replay(records: list[tuple[float, bytes]], expected: dict) -> None:
    async def scenario() -> GecoListener:
        listener = GecoListener(source_host="127.0.0.1")
        await listener.start("127.0.0.1", 0)
        try:
            sent = await replay(records, "127.0.0.1", listener.port, speed=0)
            assert sent == len(records)
            await _wait_for(lambda: listener.stats.datagrams == len(records))
        finally:
            listener.stop()
        return listener

    listener = asyncio.run(scenario())
    assert not listener.running
    assert listener.store.values() == expected
    assert listener.stats.ignored_datagrams == 0


def test_udp_listener_never_sends() -> None:
    async def scenario() -> None:
        listener = GecoListener()
        await listener.start("127.0.0.1", 0)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.setblocking(False)
            try:
                for data in (REQ_76, RSP_76, b"garbage"):
                    sock.sendto(data, ("127.0.0.1", listener.port))
                await _wait_for(lambda: listener.stats.datagrams == 3)
                await asyncio.sleep(0.1)
                with pytest.raises(BlockingIOError):
                    sock.recvfrom(1024)
            finally:
                listener.stop()

    asyncio.run(scenario())


def test_async_stop_frees_the_port() -> None:
    async def scenario() -> None:
        listener = GecoListener()
        await listener.start("127.0.0.1", 0)
        port = listener.port
        await listener.async_stop()
        again = GecoListener()
        await again.start("127.0.0.1", port)  # no "address in use" / bez „adres zajęty”
        await again.async_stop()

    asyncio.run(scenario())


def test_start_twice_fails() -> None:
    async def scenario() -> None:
        listener = GecoListener()
        await listener.start("127.0.0.1", 0)
        try:
            with pytest.raises(RuntimeError):
                await listener.start("127.0.0.1", 0)
        finally:
            listener.stop()

    asyncio.run(scenario())
