"""Tests of active polling against the simulated controller (no real bus).

Testy aktywnego odpytywania z symulowanym sterownikiem (bez prawdziwej magistrali).
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

import geco.poller as poller_module
from geco import FrameParser, GecoListener, RegisterStore, build_frame, decode_frame
from geco.poller import EkontrolSync, Poller, WriteError, read_request, write_request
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


def test_write_request_frame_like_ekontrol() -> None:
    # Byte for byte the write ekontrol sent on 2026-12-09 (heat storage schedule Mon-Fri)
    # Bajt w bajt zapis, który ekontrol wysłał 2026-12-09 (program magazynu ciepła Pn-Pt)
    assert write_request(1246, bytes.fromhex("feffff00"), src=(1, 1)) == bytes.fromhex(
        "69040184000010890200010060800004de04feffff009c4e"
    )
    # CWU eco 43 °C (raw 430), from our address / CWU eko 43 °C (surowo 430) z naszego adresu
    frame = decode_frame(write_request(1072, (430).to_bytes(2, "little"), src=(5, 4)))
    assert (frame.src_phys, frame.src_log, frame.dst_phys, frame.dst_log) == (5, 4, 4, 2)
    assert (frame.function, frame.start, frame.count, frame.data) == (0x60, 1072, 2, b"\xae\x01")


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


SERIES_END = _frame(CONTROLLER, EKONTROL, 0x50, 1416, bytes(72))


def _scheduled(interval: float) -> tuple[EkontrolSync, Poller]:
    """A poller next to ekontrol whose series (start 100.0) was heard in full.

    Poller obok ekontrol, którego seria (start 100,0) została usłyszana w całości.
    """
    sync = EkontrolSync(clock=lambda: 0.0)
    sync.observe(SERIES_START, 100.0)
    sync.observe(SERIES_END, 104.0)
    return sync, Poller(GecoListener(), ("127.0.0.1", 1), interval=interval, sync=sync)


def test_schedule_counts_from_ekontrol_series() -> None:
    # The series already read everything: no read right after it, and 2 reads spread evenly
    # before the next one / seria już odczytała wszystko: bez odczytu zaraz po niej, potem
    # 2 odczyty równo rozłożone przed następną
    sync, poller = _scheduled(20.0)
    assert sync.last_full_read == 100.0
    assert poller.reads_between_series() == 2
    sync.observe(POLL_76, 102.0)
    assert poller.next_poll_at(102.0) == pytest.approx(105.5)  # series + guard / seria + margines
    sync.observe(POLL_76, 106.0)
    assert poller.next_poll_at(106.0) == pytest.approx(100.0 + 56.6 / 3)
    poller._last_cycle_at = 119.5  # our read started late (window) / nasz odczyt zaczął się później
    sync.observe(POLL_76, 120.0)
    # On the grid from the series, the delay does not add up / na siatce od serii, bez sumowania
    assert poller.next_poll_at(120.0) == pytest.approx(100.0 + 2 * 56.6 / 3)
    poller._last_cycle_at = 139.0
    sync.observe(POLL_76, 140.0)
    # The third read would come shortly before the next series: left to ekontrol
    # Trzeci odczyt wypadłby tuż przed następną serią: zostaje dla ekontrol
    assert poller.next_poll_at(140.0) == pytest.approx(156.6 + 4.5 + 1.0)
    sync.observe(SERIES_START, 156.6)
    sync.observe(SERIES_END, 160.6)
    sync.observe(POLL_76, 162.2)
    assert poller.next_poll_at(162.2) == pytest.approx(156.6 + 56.6 / 3)


def test_schedule_reads_when_the_series_does_not_come() -> None:
    sync, poller = _scheduled(20.0)
    poller._last_cycle_at = 139.0
    sync.observe(POLL_76, 162.0)
    # The series expected at 156.6 did not come: read now / oczekiwanej serii nie było: odczyt
    assert poller.next_poll_at(162.2) == pytest.approx(156.6)


def test_schedule_without_reads_when_ekontrol_reads_often_enough() -> None:
    sync, poller = _scheduled(60.0)
    assert poller.reads_between_series() == 0
    sync.observe(POLL_76, 110.0)
    assert poller.next_poll_at(110.0) == pytest.approx(156.6 + 4.5 + 1.0)


def test_schedule_without_ekontrol() -> None:
    poller = Poller(GecoListener(), ("127.0.0.1", 1), interval=20.0)
    assert poller.reads_between_series() is None
    unheard = Poller(GecoListener(), ("127.0.0.1", 1), interval=20.0, sync=EkontrolSync())
    assert unheard.reads_between_series() is None  # no series heard / serii nie słychać
    assert poller.next_poll_at(5.0) == 5.0  # first read at once / pierwszy odczyt od razu
    poller._last_cycle_at = 5.0
    assert poller.next_poll_at(6.0) == 25.0
    sync, poller = _scheduled(20.0)
    poller._last_cycle_at = 110.0
    sync.observe(POLL_76, 105.0)
    # ekontrol silent for 10 s: plain interval / ekontrol milczy 10 s: zwykły interwał
    assert poller.next_poll_at(116.0) == 130.0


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
    """Time scaled down: register 76 every 1.6 s, full series every 6 s, write every 4.4 s.

    Czas przeskalowany: rejestr 76 co 1,6 s, pełna seria co 6 s, zapis co 4,4 s.
    """

    async def scenario() -> None:
        listener, simulator = await _start(memory, answer_delay=0.008, answer_time=0.01)
        simulator.start_ekontrol(
            poll_period=1.6, cycle_period=6.0, series_spacing=0.03, first_series_after=0.1,
            write_period=4.4, quiet_after=0.12,
        )  # fmt: skip
        sync = EkontrolSync(
            poll_period=1.6, after_poll=0.2, guard=0.15, cycle_period=6.0, series_length=0.7,
            write_period=4.4, write_length=0.05, event_guard=0.2, activity_hold=0.15,
            quiet_gap=0.01, presence_timeout=4.0, events_timeout=8.0,
        )  # fmt: skip
        poller = Poller(
            listener, _target(simulator), sync=sync, timeout=0.15, transaction=0.05,
            quiet_gap=0.01,
        )  # fmt: skip
        windows = []
        try:
            for _ in range(2):
                assert await poller.poll_once()
                windows.append(poller.stats.last_cycle_windows)
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert simulator.collisions == 0
        assert simulator.ekontrol_repeats == 0  # never right after ekontrol's answer
        assert windows == [1, 1]  # each full read in one gap / każdy odczyt w jednym odstępie
        # The estimate used to pick a window covers the real read (measured 2026-12-13: it did
        # not, and a read spilled into the next gap) / szacunek do wyboru okna pokrywa
        # rzeczywisty odczyt (pomiar 2026-12-13: nie pokrywał i odczyt wszedł w następny odstęp)
        estimate = len(PCCO_READ_BLOCKS) * poller.request_time + poller.transaction
        assert poller.stats.last_cycle_seconds <= estimate
        assert poller.stats.timeouts == 0
        assert poller.stats.responses == 2 * len(PCCO_READ_BLOCKS)
        values = listener.store.values()
        assert {a: values[a] for a in expected} == expected

    asyncio.run(scenario())


# --- Writing settings / zapis nastaw ---

CWU_ECO = 1072


@pytest.fixture
def fast_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    # Longer than the simulated bus stays busy after an answer (answer_time 21 ms)
    # Dłużej, niż symulowana magistrala jest zajęta po odpowiedzi (answer_time 21 ms)
    monkeypatch.setattr(poller_module, "WRITE_RETRY_DELAY", 0.05)
    monkeypatch.setattr(poller_module, "CONFIRM_DELAY", 0.02)
    monkeypatch.setattr(poller_module, "WRITE_SPACING", 0.2)


async def _writer(
    memory: dict[int, int], **options
) -> tuple[GecoListener, ControllerSimulator, Poller]:
    """Listener, simulator and poller that already know the current CWU eco setting.

    Odbiornik, symulator i poller, które już znają bieżącą nastawę CWU eko.
    """
    # The simulator forwards an answer when it starts and keeps the bus busy for answer_time;
    # the real converter forwards it when it is complete, so keep that short here
    # Symulator przekazuje odpowiedź na jej początku i trzyma magistralę przez answer_time;
    # prawdziwy konwerter przekazuje ją po całości, więc tutaj ten czas jest krótki
    listener, simulator = await _start(
        dict(memory), answer_delay=0.005, answer_time=0.002, **options
    )
    poller = Poller(listener, _target(simulator), timeout=0.1, quiet_gap=0.005, address=(5, 4))
    assert await poller.read(CWU_ECO, 2) is not None
    return listener, simulator, poller


async def _close(listener: GecoListener, simulator: ControllerSimulator, poller: Poller) -> None:
    await poller.stop()
    await simulator.stop()
    await listener.async_stop()


def test_set_value_writes_and_confirms(memory: dict, fast_writes: None) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            before = listener.store.value(CWU_ECO)
            new = 41 if before != 41 else 42
            assert await poller.set_value(CWU_ECO, new) == new
            # Shown only after the controller's answer to the read / dopiero po odczycie
            assert listener.store.value(CWU_ECO) == new
        finally:
            await _close(listener, simulator, poller)
        assert simulator.writes == [(CWU_ECO, (new * 10).to_bytes(2, "little"), (5, 4))]
        stats = poller.stats
        assert (stats.write_requests, stats.writes_confirmed, stats.writes_failed) == (1, 1, 0)
        assert listener.sent_datagrams == 3  # read, write, confirming read / odczyt, zapis, odczyt

    asyncio.run(scenario())


def test_quick_changes_one_after_another(memory: dict, fast_writes: None) -> None:
    # Seen on 2026-12-24: the box sent two values at once; the second write came 0.09 s after
    # the first, got "busy", and the first change ended "not confirmed"
    # Widziane 2026-12-24: pole wysłało dwie wartości naraz; drugi zapis 0,09 s po pierwszym
    # dostał „zajęty”, a pierwsza zmiana skończyła się „niepotwierdzona”
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory, write_busy_time=0.15)
        try:
            results = await asyncio.gather(
                poller.set_value(CWU_ECO, 41), poller.set_value(CWU_ECO, 40)
            )
        finally:
            await _close(listener, simulator, poller)
        assert results == [41, 40]
        assert listener.store.value(CWU_ECO) == 40
        assert [data for _, data, _ in simulator.writes] == [b"\x9a\x01", b"\x90\x01"]
        stats = poller.stats
        assert (stats.write_errors, stats.writes_failed, stats.writes_confirmed) == (0, 0, 2)

    asyncio.run(scenario())


def test_only_the_newest_waiting_change_is_written(memory: dict, fast_writes: None) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            results = await asyncio.gather(
                poller.set_value(CWU_ECO, 41),
                poller.set_value(CWU_ECO, 40),  # replaced while waiting / zastąpiona w kolejce
                poller.set_value(CWU_ECO, 39),
            )
        finally:
            await _close(listener, simulator, poller)
        assert results == [41, None, 39]
        assert [data for _, data, _ in simulator.writes] == [b"\x9a\x01", b"\x86\x01"]
        assert poller.stats.writes_superseded == 1
        assert poller.stats.writes_failed == 0

    asyncio.run(scenario())


def test_set_value_unchanged_sends_nothing(memory: dict) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            current = listener.store.value(CWU_ECO)
            assert await poller.set_value(CWU_ECO, current) == current
        finally:
            await _close(listener, simulator, poller)
        assert simulator.write_requests == 0
        assert listener.sent_datagrams == 1  # only the first read / tylko pierwszy odczyt

    asyncio.run(scenario())


def test_write_retried_after_busy_answer(memory: dict, fast_writes: None) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory, reject_writes=1)
        try:
            await poller.set_value(CWU_ECO, 30)
        finally:
            await _close(listener, simulator, poller)
        assert (poller.stats.write_requests, poller.stats.write_errors) == (2, 1)
        assert poller.stats.writes_confirmed == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ({"reject_writes": 5}, "rejected"),  # always busy / ciągle zajęty
        ({"ignore_writes": 5}, "no_answer"),
        ({"apply_writes": False}, "not_confirmed"),  # confirmed, value kept / wartość bez zmian
    ],
)
def test_write_failures(memory: dict, fast_writes: None, options: dict, reason: str) -> None:
    async def scenario() -> WriteError:
        listener, simulator, poller = await _writer(memory, **options)
        try:
            with pytest.raises(WriteError) as caught:
                await poller.set_value(CWU_ECO, 30)
        finally:
            await _close(listener, simulator, poller)
        assert poller.stats.writes_failed == 1
        assert poller.stats.last_write_error is not None
        return caught.value

    error = asyncio.run(scenario())
    assert (error.reason, error.address) == (reason, CWU_ECO)
    assert error.code == (9 if reason == "rejected" else None)


@pytest.mark.parametrize(
    ("address", "value", "reason"),
    [
        (1186, 30, "not_allowed"),  # CO1 comfort setpoint: not on the list / spoza listy
        (CWU_ECO, 66, "out_of_range"),  # 10-65 °C (user 2026-12-24)
        (CWU_ECO, 9, "out_of_range"),
        (CWU_ECO, 42.5, "out_of_range"),  # step 1 °C / krok 1 °C
    ],
)
def test_set_value_checks(memory: dict, address: int, value: float, reason: str) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            with pytest.raises(WriteError) as caught:
                await poller.set_value(address, value)
        finally:
            await _close(listener, simulator, poller)
        assert caught.value.reason == reason
        assert simulator.write_requests == 0

    asyncio.run(scenario())


def test_minimum_supply_stays_below_maximum(memory: dict) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            assert await poller.read(1234, 4) is not None  # 1234 min, 1236 max
            maximum = listener.store.value(1236)
            minimum = listener.store.value(1234)
            with pytest.raises(WriteError) as low:
                await poller.set_value(1234, maximum)
            with pytest.raises(WriteError) as high:
                await poller.set_value(1236, minimum)
        finally:
            await _close(listener, simulator, poller)
        assert low.value.reason == high.value.reason == "min_not_below_max"
        assert simulator.write_requests == 0

    asyncio.run(scenario())


def test_hourly_program_takes_any_hours(memory: dict, fast_writes: None) -> None:
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            assert await poller.read(1246, 4) is not None
            assert await poller.set_value(1246, 0x00FFFFFF) == 0x00FFFFFF
            with pytest.raises(WriteError) as caught:
                await poller.set_value(1250, 0x01000000)  # a 25th hour / 25. godzina
        finally:
            await _close(listener, simulator, poller)
        assert simulator.writes == [(1246, b"\xff\xff\xff\x00", (5, 4))]
        assert caught.value.reason == "out_of_range"

    asyncio.run(scenario())


def test_room_temperature_step_of_a_tenth(memory: dict, fast_writes: None) -> None:
    # 1176/1178: 10-30 °C, step 0.1 (user 2026-12-26) / krok 0,1
    async def scenario() -> None:
        listener, simulator, poller = await _writer(memory)
        try:
            assert await poller.read(1176, 2) is not None
            assert await poller.set_value(1176, 21.5) == 21.5
            with pytest.raises(WriteError) as caught:
                await poller.set_value(1176, 21.55)
        finally:
            await _close(listener, simulator, poller)
        assert simulator.writes == [(1176, (215).to_bytes(2, "little"), (5, 4))]
        assert caught.value.reason == "out_of_range"

    asyncio.run(scenario())


def test_set_value_needs_current_value() -> None:
    async def scenario() -> None:
        listener = GecoListener()
        await listener.start("127.0.0.1", 0)
        poller = Poller(listener, ("127.0.0.1", 9), quiet_gap=0.005)
        try:
            with pytest.raises(WriteError) as caught:
                await poller.set_value(CWU_ECO, 40)
        finally:
            await poller.stop()
            await listener.async_stop()
        assert caught.value.reason == "no_data"
        assert listener.sent_datagrams == 0

    asyncio.run(scenario())


def test_write_during_polling_next_to_ekontrol(memory: dict, fast_writes: None) -> None:
    """A write while a full read is going on, with ekontrol on the bus (time scaled down).

    Zapis w trakcie pełnego odczytu, przy ekontrol na magistrali (czas przeskalowany).
    """

    async def scenario() -> None:
        listener, simulator = await _start(dict(memory), answer_delay=0.008, answer_time=0.01)
        simulator.start_ekontrol(
            poll_period=1.6, cycle_period=6.0, series_spacing=0.03, first_series_after=0.1,
            write_period=4.4, quiet_after=0.12,
        )  # fmt: skip
        sync = EkontrolSync(
            poll_period=1.6, after_poll=0.2, guard=0.15, cycle_period=6.0, series_length=0.7,
            write_period=4.4, write_length=0.05, event_guard=0.2, activity_hold=0.15,
            quiet_gap=0.01, presence_timeout=4.0, events_timeout=8.0,
        )  # fmt: skip
        poller = Poller(
            listener, _target(simulator), sync=sync, timeout=0.15, transaction=0.05,
            quiet_gap=0.01, address=(5, 4),
        )  # fmt: skip
        try:
            assert await poller.poll_once()  # knows the current value / zna bieżącą wartość
            current = listener.store.value(CWU_ECO)
            new = 40 if current != 40 else 41
            read, written = await asyncio.gather(poller.poll_once(), poller.set_value(CWU_ECO, new))
        finally:
            await poller.stop()
            await simulator.stop()
            await listener.async_stop()
        assert read and written == new
        assert listener.store.value(CWU_ECO) == new
        assert simulator.collisions == 0
        assert simulator.ekontrol_repeats == 0  # never right after ekontrol's answer
        assert len(simulator.writes) == 1

    asyncio.run(scenario())
