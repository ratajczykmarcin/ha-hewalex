"""Active polling: read requests sent by the integration (only when the user turns it on).

Aktywne odpytywanie: zapytania odczytu wysyłane przez integrację (tylko gdy włączy to użytkownik).

ekontrol is normally the bus master and a second master collides with it (measured on
2026-12-10: ~800 repeated ekontrol requests per hour while Node-RED was polling). Therefore, with
ekontrol present, requests are sent only in quiet windows: right after the controller answered
ekontrol's register 76 poll (every ~3.1 s) and outside ekontrol's full read series (every
~56.6 s). Without ekontrol the poller is the only master and only waits for a quiet bus.
Masterem jest zwykle ekontrol, a drugi master z nim koliduje (pomiar 2026-12-10: ok. 800
powtórzonych zapytań ekontrol na godzinę przy odpytywaniu przez Node-RED). Dlatego przy obecnym
ekontrol zapytania idą tylko w oknach ciszy: zaraz po odpowiedzi sterownika na odczyt rejestru 76
przez ekontrol (co ok. 3,1 s) i poza pełną serią odczytów ekontrol (co ok. 56,6 s). Bez ekontrol
poller jest jedynym masterem i czeka tylko na cichą magistralę.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .frame import Frame, Function, build_frame
from .listener import GecoListener
from .registers import PCCO_READ_BLOCKS
from .store import CONTROLLER_LOG, CONTROLLER_PHYS

_LOGGER = logging.getLogger(__name__)

# Our address as a master: the one Node-RED used / nasz adres jako mastera: taki jak w Node-RED
POLLER_PHYS = 3
POLLER_LOG = 3
EKONTROL_PHYS = 1
EKONTROL_POLL_REGISTER = 76
FIRST_BLOCK = 100  # ekontrol's series starts here / tu zaczyna się seria ekontrol
LAST_BLOCK = 1416  # and ends here / a tu kończy

RESPONSE_TIMEOUT = 0.3  # s; ekontrol itself waits ~0.4 s / ekontrol czeka ok. 0,4 s
QUIET_GAP = 0.05  # s of silence before we send / sekundy ciszy przed nadaniem
# Time reserved for one request and its answer: the longest answer (80 B) takes ~21 ms at
# 38400 baud, the request ~5 ms and the controller answers after ~25 ms; with a margin.
# Czas na jedno zapytanie z odpowiedzią: najdłuższa odpowiedź (80 B) trwa ok. 21 ms przy 38400,
# zapytanie ok. 5 ms, a sterownik odpowiada po ok. 25 ms; z zapasem.
TRANSACTION = 0.12


def read_request(
    start: int,
    count: int,
    *,
    src: tuple[int, int] = (POLLER_PHYS, POLLER_LOG),
    dst: tuple[int, int] = (CONTROLLER_PHYS, CONTROLLER_LOG),
) -> bytes:
    """Read request frame / ramka zapytania odczytu."""
    return build_frame(
        dst_phys=dst[0], src_phys=src[0], dst_log=dst[1], src_log=src[1],
        function=Function.READ_REQUEST, start=start, count=count,
    )  # fmt: skip


class EkontrolSync:
    """Learns ekontrol's timing from the traffic and says when sending is safe.

    Uczy się rytmu ekontrol z ruchu na magistrali i mówi, kiedy można bezpiecznie nadawać.

    A window opens when the controller answers ekontrol's register 76 poll and lasts until
    shortly before the next one. Windows that overlap ekontrol's full read series (seen or
    expected) are skipped. When ekontrol has been silent for ``presence_timeout`` seconds it is
    treated as absent and only a quiet bus is required.
    Okno otwiera się, gdy sterownik odpowie na odczyt rejestru 76 przez ekontrol, i trwa do chwili
    tuż przed następnym. Okna nachodzące na pełną serię odczytów ekontrol (trwającą albo oczekiwaną)
    są pomijane. Gdy ekontrol milczy przez ``presence_timeout`` sekund, uznajemy go za nieobecnego
    i wymagamy tylko cichej magistrali.
    """

    def __init__(
        self,
        *,
        poll_period: float = 3.1,
        cycle_period: float = 56.6,
        series_length: float = 4.5,
        guard: float = 0.3,
        quiet_gap: float = QUIET_GAP,
        presence_timeout: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.poll_period = poll_period
        self.cycle_period = cycle_period
        self.series_length = series_length
        self.guard = guard
        self.quiet_gap = quiet_gap
        self.presence_timeout = presence_timeout
        self._clock = clock
        self.last_frame_at: float | None = None
        self.last_poll_at: float | None = None  # ekontrol's register 76 request
        self.window_from: float | None = None
        self.window_until: float | None = None
        self.series_start: float | None = None
        self._last_series_request: float | None = None
        self._window_event = asyncio.Event()

    def observe(self, frame: Frame, now: float) -> None:
        """Frame handler for the listener / obsługa ramek dla odbiornika."""
        self.last_frame_at = now
        if frame.function == Function.READ_REQUEST and frame.src_phys == EKONTROL_PHYS:
            if frame.start == EKONTROL_POLL_REGISTER:
                interval = None if self.last_poll_at is None else now - self.last_poll_at
                if (
                    interval is not None
                    and abs(interval - self.poll_period) < 0.3 * self.poll_period
                ):
                    # Smooth the period; skip gaps and retries (a too long period gives too
                    # long windows) / wygładzanie okresu; bez przerw i ponowień (za długi okres
                    # to za długie okna)
                    self.poll_period += 0.2 * (interval - self.poll_period)
                self.last_poll_at = now
            elif frame.start == FIRST_BLOCK and (
                self._last_series_request is None or now - self._last_series_request > 5.0
            ):
                if self.series_start is not None and 30.0 < now - self.series_start < 120.0:
                    self.cycle_period += 0.2 * (now - self.series_start - self.cycle_period)
                self.series_start = now
            if frame.start != EKONTROL_POLL_REGISTER:
                self._last_series_request = now
        elif (
            frame.function == Function.READ_RESPONSE
            and frame.dst_phys == EKONTROL_PHYS
            and frame.start is not None
        ):
            if frame.start == EKONTROL_POLL_REGISTER and self.last_poll_at is not None:
                self.window_from = now
                self.window_until = self.last_poll_at + self.poll_period - self.guard
                self._window_event.set()
            elif frame.start == LAST_BLOCK and self.series_start is not None:
                self.series_length = max(self.series_length, now - self.series_start)

    def ekontrol_present(self, now: float) -> bool:
        return self.last_poll_at is not None and now - self.last_poll_at < self.presence_timeout

    def in_series(self, now: float, duration: float) -> bool:
        """True if [now, now + duration] touches ekontrol's read series (current or next).

        Prawda, jeśli [now, now + duration] dotyka serii odczytów ekontrol (bieżącej lub następnej).
        """
        if self.series_start is None:
            return False
        for start in (self.series_start, self.series_start + self.cycle_period):
            if (
                now + duration > start - self.guard
                and now < start + self.series_length + self.guard
            ):
                return True
        return False

    def window_remaining(self, now: float) -> float:
        """Seconds left in the current window, 0 if none / sekundy do końca okna, 0 gdy brak."""
        if self.window_from is None or self.window_until is None:
            return 0.0
        if not self.window_from <= now < self.window_until:
            return 0.0
        return self.window_until - now

    def quiet(self, now: float) -> bool:
        return self.last_frame_at is None or now - self.last_frame_at >= self.quiet_gap

    def can_send(self, duration: float, now: float | None = None) -> bool:
        """Can a transaction of ``duration`` seconds start now? / czy można teraz nadać?"""
        now = self._clock() if now is None else now
        if not self.quiet(now):
            return False
        if not self.ekontrol_present(now):
            return True
        return self.window_remaining(now) >= duration and not self.in_series(now, duration)

    async def wait_for_window(self, duration: float) -> None:
        """Wait until a transaction of ``duration`` seconds may start.

        Czeka, aż będzie można rozpocząć transakcję trwającą ``duration`` sekund.
        """
        while not self.can_send(duration):
            now = self._clock()
            if self.ekontrol_present(now) and self.window_remaining(now) < duration:
                # Wait for the next window (or re-check presence after a while)
                # Czekamy na następne okno (albo po chwili sprawdzamy obecność ekontrol)
                self._window_event.clear()
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(self.poll_period + 1.0):
                        await self._window_event.wait()
            else:
                await asyncio.sleep(self.quiet_gap / 2)


@dataclass
class PollerStats:
    """Counters of our own requests / liczniki naszych zapytań."""

    cycles: int = 0
    requests: int = 0
    responses: int = 0
    error_responses: int = 0
    timeouts: int = 0
    retries: int = 0
    last_cycle_seconds: float | None = None
    last_cycle_complete: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "cycles": self.cycles,
            "requests": self.requests,
            "responses": self.responses,
            "error_responses": self.error_responses,
            "timeouts": self.timeouts,
            "retries": self.retries,
            "last_cycle_seconds": None
            if self.last_cycle_seconds is None
            else round(self.last_cycle_seconds, 2),
            "last_cycle_complete": self.last_cycle_complete,
        }


class Poller:
    """Sends read requests through the listener and waits for the controller's answers.

    Wysyła zapytania odczytu przez odbiornik i czeka na odpowiedzi sterownika.

    The answers reach the register store the usual way (the listener decodes them); the poller
    only matches them to its requests. One request at a time.
    Odpowiedzi trafiają do magazynu rejestrów zwykłą drogą (dekoduje je odbiornik); poller tylko
    dopasowuje je do swoich zapytań. Jedno zapytanie naraz.
    """

    def __init__(
        self,
        listener: GecoListener,
        target: tuple[str, int],
        *,
        interval: float = 20.0,
        blocks: Sequence[tuple[int, int]] = PCCO_READ_BLOCKS,
        sync: EkontrolSync | None = None,
        address: tuple[int, int] = (POLLER_PHYS, POLLER_LOG),
        controller: tuple[int, int] = (CONTROLLER_PHYS, CONTROLLER_LOG),
        timeout: float = RESPONSE_TIMEOUT,
        retries: int = 1,
        transaction: float = TRANSACTION,
        quiet_gap: float = QUIET_GAP,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.listener = listener
        self.target = target
        self.interval = interval
        self.blocks = tuple(blocks)
        self.sync = sync
        self.address = address
        self.controller = controller
        self.timeout = timeout
        self.retries = retries
        self.transaction = transaction
        self.quiet_gap = quiet_gap
        self.stats = PollerStats()
        self._clock = clock
        self._pending: tuple[int, asyncio.Future[Frame]] | None = None
        self._removers = [listener.add_frame_handler(self._on_frame)]
        if sync is not None:
            self._removers.append(listener.add_frame_handler(sync.observe))
        self._task: asyncio.Task[None] | None = None

    def close(self) -> None:
        """Stop listening for frames / koniec obserwowania ramek."""
        for remove in self._removers:
            remove()
        self._removers.clear()

    def _on_frame(self, frame: Frame, now: float) -> None:
        if self._pending is None:
            return
        start, future = self._pending
        if (
            not future.done()
            and frame.function == Function.READ_RESPONSE
            and (frame.src_phys, frame.src_log) == self.controller
            and (frame.dst_phys, frame.dst_log) == self.address
            and (frame.is_error or frame.start == start)
        ):
            future.set_result(frame)

    async def _wait_quiet(self) -> None:
        while True:
            last = self.listener.stats.last_frame_at
            if last is None or self._clock() - last >= self.quiet_gap:
                return
            await asyncio.sleep(self.quiet_gap / 2)

    async def read(self, start: int, count: int) -> Frame | None:
        """Read one block; returns the answer or None / odczyt jednego bloku."""
        request = read_request(start, count, src=self.address, dst=self.controller)
        loop = asyncio.get_running_loop()
        for attempt in range(1 + self.retries):
            if attempt:
                self.stats.retries += 1
            if self.sync is not None:
                await self.sync.wait_for_window(self.transaction)
            else:
                await self._wait_quiet()
            future: asyncio.Future[Frame] = loop.create_future()
            self._pending = (start, future)
            try:
                self.listener.send(request, self.target)
                self.stats.requests += 1
                async with asyncio.timeout(self.timeout):
                    frame = await future
            except TimeoutError:
                self.stats.timeouts += 1
                continue
            finally:
                self._pending = None
            if frame.is_error:
                self.stats.error_responses += 1
            else:
                self.stats.responses += 1
            return frame
        return None

    async def poll_once(self) -> bool:
        """Read every block once; True if all answered / odczyt wszystkich bloków raz."""
        started = self._clock()
        complete = True
        for start, count in self.blocks:
            frame = await self.read(start, count)
            complete &= frame is not None and not frame.is_error
        self.stats.cycles += 1
        self.stats.last_cycle_seconds = self._clock() - started
        self.stats.last_cycle_complete = complete
        return complete

    async def run(self) -> None:
        """Poll every ``interval`` seconds until cancelled / odpytuj co ``interval`` sekund."""
        while True:
            started = self._clock()
            try:
                await self.poll_once()
            except RuntimeError as err:  # listener stopped / odbiornik zatrzymany
                _LOGGER.debug("Polling stopped: %s", err)
                return
            await asyncio.sleep(max(0.0, self.interval - (self._clock() - started)))

    def start(self) -> asyncio.Task[None]:
        """Start polling in the background / start odpytywania w tle."""
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self.run())
        return self._task

    async def stop(self) -> None:
        """Stop polling and stop watching frames / koniec odpytywania i obserwowania ramek."""
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self.close()
