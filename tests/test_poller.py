"""Tests of active polling against the simulated controller (no real bus).

Testy aktywnego odpytywania z symulowanym sterownikiem (bez prawdziwej magistrali).
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from geco import FrameParser, GecoListener, RegisterStore, build_frame, decode_frame
from geco.poller import EkontrolSync, Poller, read_request
from geco.registers import PCCO_READ_BLOCKS
from replay import load_records
from simulator import ControllerSimulator, memory_from_capture

FIXTURE = Path(__file__).parent / "fixtures" / "capture_20261209_cwu_change.jsonl"


@pytest.fixture(scope="module")
def memory() -> dict[int, int]:
    return memory_from_capture(FIXTURE)


@pytest.fixture(scope="module")
def expected() -> dict[int, int | float]:
    store, parser = RegisterStore(), FrameParser()
    for stamp, data in load_records(FIXTURE):
        for frame in parser.feed(data):
            store.apply(frame, stamp)
    # Register 76 is not in the read blocks (ekontrol polls it alone)
    # Rejestru 76 nie ma w blokach odczytu (ekontrol pyta o niego osobno)
    return {address: value for address, value in store.values().items() if address != 76}


def _frame(src: tuple[int, int], dst: tuple[int, int], function: int, start: int, data=b""):
    return decode_frame(
        build_frame(
            dst_phys=dst[0], src_phys=src[0], dst_log=dst[1], src_log=src[1],
            function=function, start=start, count=len(data) or 2, data=data,
        )
    )  # fmt: skip


EKONTROL, CONTROLLER = (1, 1), (4, 2)
POLL_76 = _frame(EKONTROL, CONTROLLER, 0x40, 76)
ANSWER_76 = _frame(CONTROLLER, EKONTROL, 0x50, 76, b"\x00\x00")
SERIES_START = _frame(EKONTROL, CONTROLLER, 0x40, 100)


def test_read_request_frame() -> None:
    frame = decode_frame(read_request(100, 60))
    assert (frame.src_phys, frame.src_log, frame.dst_phys, frame.dst_log) == (3, 3, 4, 2)
    assert (frame.function, frame.start, frame.count) == (0x40, 100, 60)


def test_sync_window_after_register_76() -> None:
    sync = EkontrolSync(clock=lambda: 0.0, events_timeout=0)  # learning tested apart
    sync.observe(POLL_76, 10.0)
    sync.observe(ANSWER_76, 10.02)
    # Right after the answer ekontrol still watches the bus and repeats its poll if disturbed
    # (measured 2026-12-13) / tuż po odpowiedzi ekontrol obserwuje magistralę i powtarza odczyt
    assert not sync.can_send(0.12, now=10.1)
    assert not sync.can_send(0.12, now=10.5)
    assert sync.can_send(0.12, now=10.7)
    assert sync.window_remaining(10.7) == pytest.approx(10.0 + 3.1 - 0.4 - 10.7)
    assert not sync.can_send(0.12, now=12.65)  # next poll is close / następny odczyt blisko


def test_sync_skips_ekontrol_series() -> None:
    sync = EkontrolSync()
    sync.observe(SERIES_START, 20.0)
    assert sync.busy(20.5, 0.12)  # series in progress / seria trwa
    assert sync.busy(76.0, 0.12)  # next series expected at ~76.6 / następna ok. 76,6
    assert not sync.busy(70.0, 0.12)


def test_sync_skips_ekontrol_write() -> None:
    sync = EkontrolSync()
    write = _frame(EKONTROL, CONTROLLER, 0x60, 50, bytes(26))
    sync.observe(write, 30.0)
    assert sync.busy(30.5, 0.12)
    assert sync.busy(91.0, 0.12)  # next write expected at ~91.7 / następny zapis ok. 91,7
    assert not sync.busy(85.0, 0.12)


def test_sync_without_ekontrol_needs_only_quiet_bus() -> None:
    sync = EkontrolSync(clock=lambda: 0.0, events_timeout=0)  # learning tested apart
    sync.observe(POLL_76, 0.0)
    sync.observe(ANSWER_76, 0.02)
    assert not sync.can_send(0.12, now=5.0)  # ekontrol present, outside the window
    assert sync.can_send(0.12, now=11.0)  # silent for 10 s: treated as absent / uznany za nieobecny


def test_sync_waits_to_learn_after_start() -> None:
    # Right after the start ekontrol's rhythm is unknown: no sending until it is seen or
    # presence_timeout has passed / tuż po starcie rytm ekontrol jest nieznany
    sync = EkontrolSync(clock=lambda: 100.0)
    assert sync.learning(105.0)
    assert not sync.can_send(0.12, now=105.0)
    assert sync.can_send(0.12, now=111.0)  # no ekontrol: free bus / brak ekontrol


def test_sync_waits_for_ekontrol_series_and_write() -> None:
    # With ekontrol present, its series and write must be seen first to be predictable
    # Przy obecnym ekontrol najpierw trzeba zobaczyć jego serię i zapis, żeby je przewidzieć
    sync = EkontrolSync(clock=lambda: 100.0)
    sync.observe(SERIES_START, 101.0)
    sync.observe(POLL_76, 110.0)
    sync.observe(ANSWER_76, 110.02)
    assert sync.learning(110.7)
    assert not sync.can_send(0.12, now=110.7)  # write not seen yet / zapisu jeszcze nie było
    sync.observe(_frame(EKONTROL, CONTROLLER, 0x60, 50, bytes(26)), 112.9)
    assert not sync.learning(113.0)
    sync.observe(POLL_76, 113.1)
    sync.observe(ANSWER_76, 113.12)
    assert not sync.can_send(0.12, now=113.8)  # ~1 s around the write / ok. 1 s wokół zapisu
    sync.observe(POLL_76, 116.2)
    sync.observe(ANSWER_76, 116.22)
    assert sync.can_send(0.12, now=116.9)


def test_sync_learns_poll_period() -> None:
    sync = EkontrolSync()
    for second in (0.0, 3.0, 6.0, 9.0, 12.0):
        sync.observe(POLL_76, second)
    assert 3.0 < sync.poll_period < 3.1


async def _start(memory: dict[int, int], **options) -> tuple[GecoListener, ControllerSimulator]:
    listener = GecoListener()
    await listener.start("127.0.0.1", 0)
    simulator = ControllerSimulator(memory, ("127.0.0.1", listener.port), **options)
    await simulator.start()
    return listener, simulator


def _target(simulator: ControllerSimulator) -> tuple[str, int]:
    return ("127.0.0.1", simulator._transport.get_extra_info("sockname")[1])  # type: ignore[union-attr]


def test_poll_once_reads_every_block(memory: dict, expected: dict) -> None:
    async def scenario() -> None:
        listener, simulator = await _start(memory, answer_delay=0.005, answer_time=0.01)
        poller = Poller(listener, _target(simulator), timeout=0.3, quiet_gap=0.005)
        try:
            assert await poller.poll_once()
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert listener.store.values() == expected
        assert poller.stats.requests == poller.stats.responses == len(PCCO_READ_BLOCKS)
        assert poller.stats.timeouts == 0
        assert simulator.collisions == 0
        assert listener.sent_datagrams == len(PCCO_READ_BLOCKS)

    asyncio.run(scenario())


def test_retry_after_lost_request(memory: dict) -> None:
    async def scenario() -> None:
        listener, simulator = await _start(memory, answer_delay=0.005, drop_requests=1)
        poller = Poller(
            listener, _target(simulator), blocks=[(100, 60)], timeout=0.1, quiet_gap=0.005
        )
        try:
            assert await poller.poll_once()
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert (poller.stats.timeouts, poller.stats.retries, poller.stats.responses) == (1, 1, 1)

    asyncio.run(scenario())


def test_gives_up_after_retries(memory: dict) -> None:
    async def scenario() -> None:
        listener, simulator = await _start(memory, drop_requests=10)
        poller = Poller(
            listener, _target(simulator), blocks=[(100, 60)], timeout=0.05, quiet_gap=0.005
        )
        try:
            assert not await poller.poll_once()
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert poller.stats.timeouts == 2
        assert poller.stats.last_cycle_complete is False

    asyncio.run(scenario())


def test_polling_next_to_ekontrol_causes_no_collisions(memory: dict, expected: dict) -> None:
    """Time scaled down: register 76 every 0.8 s, full series every 3 s, write every 2.2 s.

    Czas przeskalowany: rejestr 76 co 0,8 s, pełna seria co 3 s, zapis co 2,2 s.
    """

    async def scenario() -> None:
        listener, simulator = await _start(memory, answer_delay=0.008, answer_time=0.01)
        simulator.start_ekontrol(
            poll_period=0.8, cycle_period=3.0, series_spacing=0.03, first_series_after=0.1,
            write_period=2.2, quiet_after=0.12,
        )  # fmt: skip
        sync = EkontrolSync(
            poll_period=0.8, after_poll=0.2, guard=0.12, cycle_period=3.0, series_length=0.7,
            write_period=2.2, write_length=0.05, event_guard=0.2, activity_hold=0.15,
            quiet_gap=0.01,
            presence_timeout=2.0, events_timeout=5.0,
        )  # fmt: skip
        poller = Poller(
            listener, _target(simulator), sync=sync, timeout=0.15, transaction=0.05,
            quiet_gap=0.01,
        )  # fmt: skip
        try:
            await asyncio.sleep(0.9)  # let the sync see one series / niech sync zobaczy serię
            assert sync.series_start is not None
            assert await poller.poll_once()
            assert await poller.poll_once()  # crosses the next series / zahacza o następną serię
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert simulator.collisions == 0
        assert simulator.ekontrol_repeats == 0  # never right after ekontrol's answer
        assert poller.stats.timeouts == 0
        assert poller.stats.responses == 2 * len(PCCO_READ_BLOCKS)
        values = listener.store.values()
        assert {a: values[a] for a in expected} == expected

    asyncio.run(scenario())
