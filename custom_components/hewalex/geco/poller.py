"""Active polling and writing settings: frames sent by the integration (only when the user
turns it on).

Aktywne odpytywanie i zapis nastaw: ramki wysyłane przez integrację (tylko gdy włączy to
użytkownik).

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
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .frame import Frame, Function, build_frame
from .limits import ALL_HOURS, LIMITS, ORDERED, WRITABLE
from .listener import GecoListener
from .registers import PCCO_READ_BLOCKS, Kind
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
# Writes: the controller answers "busy" (error code 9) to a write right after another one and
# ekontrol then repeats after ~0.4 s (2026-12-09); after the write a read confirms the value
# Zapis: na zapis tuż po innym sterownik odpowiada „zajęty” (kod błędu 9), a ekontrol ponawia po
# ok. 0,4 s (2026-12-09); po zapisie odczyt potwierdza wartość
WRITE_ATTEMPTS = 3
WRITE_RETRY_DELAY = 0.5
# Least time between two writes: "busy" came 0.09 s and once 0.52 s after another write, never
# after 0.68 s (2026-12-24); while waiting, newer changes replace older ones
# Najmniejszy odstęp między zapisami: „zajęty” przyszło 0,09 s i raz 0,52 s po innym zapisie,
# nigdy po 0,68 s (2026-12-24); w czasie czekania nowsze zmiany zastępują starsze
WRITE_SPACING = 1.0
CONFIRM_ATTEMPTS = 3
CONFIRM_DELAY = 0.5


class WriteError(Exception):
    """A setting was not written / nastawa nie została zapisana.

    ``reason``: ``not_allowed`` (not on the list of writable settings), ``out_of_range``,
    ``min_not_below_max`` (a minimum not below its maximum), ``no_data`` (the current value is
    not known yet), ``no_answer``, ``rejected`` (error answer, ``code`` set), ``not_confirmed``
    (the read after the write shows another value).
    ``reason``: ``not_allowed`` (spoza listy zapisywalnych nastaw), ``out_of_range``,
    ``min_not_below_max`` (minimum nie niższe od maksimum), ``no_data`` (bieżąca wartość jeszcze
    nieznana), ``no_answer``, ``rejected`` (odpowiedź z błędem, ustawione ``code``),
    ``not_confirmed`` (odczyt po zapisie pokazuje inną wartość).
    """

    def __init__(self, reason: str, *, address: int, code: int | None = None) -> None:
        detail = f" (code {code})" if code is not None else ""
        super().__init__(f"register {address}: {reason}{detail}")
        self.reason = reason
        self.address = address
        self.code = code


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


def write_request(
    start: int,
    data: bytes,
    *,
    src: tuple[int, int] = (POLLER_PHYS, POLLER_LOG),
    dst: tuple[int, int] = (CONTROLLER_PHYS, CONTROLLER_LOG),
) -> bytes:
    """Write request frame, as ekontrol sends it / ramka zapisu, taka jak wysyła ekontrol."""
    return build_frame(
        dst_phys=dst[0], src_phys=src[0], dst_log=dst[1], src_log=src[1],
        function=Function.WRITE_REQUEST, start=start, count=len(data), data=data,
    )  # fmt: skip


class _Periodic:
    """An ekontrol activity that repeats (its full read series, its write of block 50).

    Powtarzająca się czynność ekontrol (pełna seria odczytów, zapis bloku 50).
    """

    def __init__(self, period: float, length: float) -> None:
        self.period = period
        self.length = length
        self.last: float | None = None

    def occurred(self, now: float) -> None:
        if self.last is not None and now - self.last < 0.25 * self.period:
            return  # the same occurrence / to samo wystąpienie
        if self.last is not None and abs(now - self.last - self.period) < 0.3 * self.period:
            self.period += 0.2 * (now - self.last - self.period)
        self.last = now

    def blocks(self, now: float, duration: float, guard: float) -> bool:
        """True if [now, now + duration] touches the last or the next occurrence."""
        if self.last is None:
            return False
        for start in (self.last, self.last + self.period):
            if now + duration > start - guard and now < start + self.length + guard:
                return True
        return False


class EkontrolSync:
    """Learns ekontrol's timing from the traffic and says when sending is safe.

    Uczy się rytmu ekontrol z ruchu na magistrali i mówi, kiedy można bezpiecznie nadawać.

    Measured on the real bus (2026-12-13): ekontrol repeats its register 76 poll 0.30 s and
    0.41 s later if anything is sent right after the controller's answer, so the window opens
    only ``after_poll`` seconds after the poll and closes ``guard`` seconds before the next one
    (~2.1 s of the 3.1 s gap). ekontrol's full read series and its write of block 50 are
    predicted from their periods and avoided with ``event_guard``. When ekontrol has been
    silent for ``presence_timeout`` seconds it is treated as absent and only a quiet bus is
    required. Right after the start nothing is sent until ekontrol is seen (or found absent).
    Zmierzone na prawdziwej magistrali (2026-12-13): ekontrol powtarza odczyt rejestru 76 po
    0,30 s i 0,41 s, jeśli coś zostanie wysłane zaraz po odpowiedzi sterownika, więc okno
    otwiera się dopiero ``after_poll`` sekund po odczycie i zamyka ``guard`` sekund przed
    następnym (ok. 2,1 s z 3,1 s). Pełną serię odczytów ekontrol i jego zapis bloku 50
    przewidujemy z ich okresów i omijamy z marginesem ``event_guard``. Gdy ekontrol milczy przez
    ``presence_timeout`` sekund, uznajemy go za nieobecnego i wymagamy tylko cichej magistrali.
    Tuż po starcie nic nie jest wysyłane, dopóki ekontrol się nie pojawi (albo nie okaże się
    nieobecny).
    """

    def __init__(
        self,
        *,
        poll_period: float = 3.1,
        after_poll: float = 0.6,
        guard: float = 0.4,
        cycle_period: float = 56.6,
        series_length: float = 4.5,
        write_period: float = 61.7,
        write_length: float = 0.3,
        event_guard: float = 1.0,
        activity_hold: float = 1.0,
        quiet_gap: float = QUIET_GAP,
        presence_timeout: float = 10.0,
        events_timeout: float = 70.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.poll_period = poll_period
        self.after_poll = after_poll
        self.events_timeout = events_timeout
        self.guard = guard
        self.series = _Periodic(cycle_period, series_length)
        self.write = _Periodic(write_period, write_length)
        self.event_guard = event_guard
        self.activity_hold = activity_hold
        self.quiet_gap = quiet_gap
        self.presence_timeout = presence_timeout
        self._clock = clock
        self._started = clock()
        self.last_frame_at: float | None = None
        self.last_poll_at: float | None = None  # ekontrol's register 76 request
        self.last_activity_at: float | None = None  # any other ekontrol request / inne zapytanie
        self.window_from: float | None = None
        self.window_until: float | None = None
        # Start of ekontrol's last series whose last block was answered: every block was read
        # then, and the listener heard it / początek ostatniej serii ekontrol, w której ostatni
        # blok dostał odpowiedź: wtedy odczytano wszystkie bloki, a odbiornik to usłyszał
        self.last_full_read: float | None = None
        self._window_event = asyncio.Event()

    # Compatibility names used by diagnostics / nazwy używane przez diagnostykę
    @property
    def cycle_period(self) -> float:
        return self.series.period

    @property
    def series_length(self) -> float:
        return self.series.length

    @property
    def series_start(self) -> float | None:
        return self.series.last

    def observe(self, frame: Frame, now: float) -> None:
        """Frame handler for the listener / obsługa ramek dla odbiornika."""
        self.last_frame_at = now
        if frame.src_phys == EKONTROL_PHYS and frame.function in (
            Function.READ_REQUEST,
            Function.WRITE_REQUEST,
        ):
            if frame.function == Function.READ_REQUEST and frame.start == EKONTROL_POLL_REGISTER:
                interval = None if self.last_poll_at is None else now - self.last_poll_at
                if (
                    interval is not None
                    and abs(interval - self.poll_period) < 0.3 * self.poll_period
                ):
                    # Smooth the period; skip gaps and repeats (a too long period gives too
                    # long windows) / wygładzanie okresu; bez przerw i powtórzeń
                    self.poll_period += 0.2 * (interval - self.poll_period)
                self.last_poll_at = now
                return
            self.last_activity_at = now
            if frame.function == Function.WRITE_REQUEST:
                self.write.occurred(now)
            elif frame.start == FIRST_BLOCK:
                self.series.occurred(now)
        elif (
            frame.function == Function.READ_RESPONSE
            and frame.dst_phys == EKONTROL_PHYS
            and frame.start is not None
        ):
            if frame.start == EKONTROL_POLL_REGISTER and self.last_poll_at is not None:
                self.window_from = self.last_poll_at + self.after_poll
                self.window_until = self.last_poll_at + self.poll_period - self.guard
                self._window_event.set()
            elif (
                frame.start == LAST_BLOCK
                and self.series.last is not None
                and now - self.series.last < self.series.period / 2
            ):
                # Only during the series that is going on / tylko w trakcie bieżącej serii
                self.series.length = max(self.series.length, now - self.series.last)
                self.last_full_read = self.series.last

    def ekontrol_present(self, now: float) -> bool:
        return self.last_poll_at is not None and now - self.last_poll_at < self.presence_timeout

    def learning(self, now: float) -> bool:
        """Still learning ekontrol after the start / wciąż poznajemy ekontrol po starcie.

        First wait to see ekontrol at all; then, if it is there, wait to see one full read
        series and one write, so that both can be predicted (at most ``events_timeout``).
        Najpierw czekamy, czy ekontrol w ogóle jest; jeśli jest, czekamy na jedną pełną serię
        i jeden zapis, żeby dało się je przewidzieć (najwyżej ``events_timeout``).
        """
        elapsed = now - self._started
        if self.last_poll_at is None:
            return elapsed < self.presence_timeout
        unseen = self.series.last is None or self.write.last is None
        return unseen and elapsed < self.events_timeout

    def busy(self, now: float, duration: float) -> bool:
        """True if ekontrol's series or write is going on or expected within [now, now+duration].

        Prawda, jeśli seria albo zapis ekontrol trwa lub jest oczekiwany w [now, now+duration].
        """
        if self.last_activity_at is not None and now - self.last_activity_at < self.activity_hold:
            return True  # something besides register 76 is going on / trwa coś poza rej. 76
        return self.series.blocks(now, duration, self.event_guard) or self.write.blocks(
            now, duration, self.event_guard
        )

    # Older name / starsza nazwa
    in_series = busy

    @property
    def window_length(self) -> float:
        """Usable part of one gap between register 76 polls / użyteczna część odstępu."""
        return self.poll_period - self.after_poll - self.guard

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
        if not self.quiet(now) or self.learning(now):
            return False
        if not self.ekontrol_present(now):
            return True
        return self.window_remaining(now) >= duration and not self.busy(now, duration)

    async def wait_for_window(self, duration: float) -> None:
        """Wait until a transaction of ``duration`` seconds may start.

        Czeka, aż będzie można rozpocząć transakcję trwającą ``duration`` sekund.
        """
        while not self.can_send(duration):
            now = self._clock()
            if self.learning(now):
                await asyncio.sleep(0.2)
            elif not self.ekontrol_present(now):
                await asyncio.sleep(self.quiet_gap / 2)
            elif self.window_from is not None and now < self.window_from:
                await asyncio.sleep(self.window_from - now)  # window not open yet / okno za chwilę
            elif self.window_remaining(now) >= duration:
                await asyncio.sleep(self.quiet_gap / 2)  # busy or not quiet / zajęte albo nie cicho
            else:
                # Wait for the next window (or re-check presence after a while)
                # Czekamy na następne okno (albo po chwili sprawdzamy obecność ekontrol)
                self._window_event.clear()
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(self.poll_period + 1.0):
                        await self._window_event.wait()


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
    # Gaps between ekontrol's register 76 polls used by the last cycle: ekontrol repeats its
    # next poll after every gap with our traffic, so 1 is best (measured 2026-12-13)
    # Odstępy między odczytami rej. 76 zużyte przez ostatni odczyt: ekontrol powtarza następny
    # odczyt po każdym odstępie z naszym ruchem, więc najlepiej 1
    last_cycle_windows: int | None = None
    # Writes of settings / zapisy nastaw
    write_requests: int = 0
    writes_confirmed: int = 0
    write_errors: int = 0  # error answers / odpowiedzi z błędem
    write_timeouts: int = 0
    writes_failed: int = 0
    writes_superseded: int = 0  # skipped: a newer value came / pominięte: przyszła nowsza
    last_write_error: str | None = None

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
            "last_cycle_windows": self.last_cycle_windows,
            "write_requests": self.write_requests,
            "writes_confirmed": self.writes_confirmed,
            "write_errors": self.write_errors,
            "write_timeouts": self.write_timeouts,
            "writes_failed": self.writes_failed,
            "writes_superseded": self.writes_superseded,
            "last_write_error": self.last_write_error,
        }


class Poller:
    """Sends read and write requests through the listener and waits for the controller's answers.

    Wysyła zapytania odczytu i zapisu przez odbiornik i czeka na odpowiedzi sterownika.

    The answers reach the register store the usual way (the listener decodes them); the poller
    only matches them to its requests. One request at a time: reads and writes share a lock,
    so a write waits at most for the read going on (it is not queued behind a whole cycle).
    Odpowiedzi trafiają do magazynu rejestrów zwykłą drogą (dekoduje je odbiornik); poller tylko
    dopasowuje je do swoich zapytań. Jedno zapytanie naraz: odczyty i zapisy mają wspólną
    blokadę, więc zapis czeka najwyżej na trwający odczyt (nie na cały cykl).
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
        # Learned time from one request to the next within a read, with the answer and every
        # wait between them / wyuczony czas od zapytania do następnego w jednym odczycie, razem
        # z odpowiedzią i wszystkimi przerwami
        self.request_time = transaction
        self._prev_sent: float | None = None
        self._clock = clock
        # (expected answer, start, future) / (oczekiwana odpowiedź, adres, future)
        self._pending: tuple[int, int, asyncio.Future[Frame]] | None = None
        self._bus = asyncio.Lock()
        # One change of a setting at a time, with its confirming read; per register the number
        # of the newest request, so that only the newest of quick changes is written
        # Jedna zmiana nastawy naraz, razem z odczytem potwierdzającym; dla każdego rejestru
        # numer najnowszego żądania, żeby z szybkich zmian zapisać tylko najnowszą
        self._setting = asyncio.Lock()
        self._newest: dict[int, int] = {}
        self._last_write_at: float | None = None
        self._removers = [listener.add_frame_handler(self._on_frame)]
        if sync is not None:
            self._removers.append(listener.add_frame_handler(sync.observe))
        self._task: asyncio.Task[None] | None = None
        self._windows: set[float] = set()
        self._last_cycle_at: float | None = None  # start of our last read / początek odczytu

    def close(self) -> None:
        """Stop listening for frames / koniec obserwowania ramek."""
        for remove in self._removers:
            remove()
        self._removers.clear()

    def _on_frame(self, frame: Frame, now: float) -> None:
        if self._pending is None:
            return
        function, start, future = self._pending
        if (
            not future.done()
            and frame.function == function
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

    async def _transaction(self, request: bytes, answer: Function, start: int) -> Frame | None:
        """Send one request in a safe moment and wait for its answer; None on timeout.

        Wysyła jedno zapytanie w bezpiecznej chwili i czeka na odpowiedź; None po timeoucie.

        The caller holds the bus lock / wywołujący trzyma blokadę magistrali.
        """
        if self.sync is not None:
            await self.sync.wait_for_window(self.transaction)
        else:
            await self._wait_quiet()
        future: asyncio.Future[Frame] = asyncio.get_running_loop().create_future()
        self._pending = (answer, start, future)
        if self.sync is not None and self.sync.window_from is not None:
            self._windows.add(self.sync.window_from)
        sent = self._clock()
        if (
            answer == Function.READ_RESPONSE
            and self._prev_sent is not None
            and sent - self._prev_sent < self.timeout
        ):
            # Only after a prompt answer, not after a timeout or a wait for the next window
            # Tylko po szybkiej odpowiedzi, nie po timeoucie ani czekaniu na następne okno
            self.request_time += 0.2 * (sent - self._prev_sent - self.request_time)
        self._prev_sent = sent if answer == Function.READ_RESPONSE else None
        try:
            self.listener.send(request, self.target)
            async with asyncio.timeout(self.timeout):
                return await future
        except TimeoutError:
            return None
        finally:
            self._pending = None

    async def read(self, start: int, count: int) -> Frame | None:
        """Read one block; returns the answer or None / odczyt jednego bloku."""
        request = read_request(start, count, src=self.address, dst=self.controller)
        async with self._bus:
            for attempt in range(1 + self.retries):
                if attempt:
                    self.stats.retries += 1
                self.stats.requests += 1
                frame = await self._transaction(request, Function.READ_RESPONSE, start)
                if frame is None:
                    self.stats.timeouts += 1
                    continue
                if frame.is_error:
                    self.stats.error_responses += 1
                else:
                    self.stats.responses += 1
                return frame
        return None

    async def write(self, start: int, data: bytes) -> Frame:
        """Write registers; returns the controller's confirmation.

        Zapis rejestrów; zwraca potwierdzenie sterownika.

        An error answer or no answer is retried after ``WRITE_RETRY_DELAY`` (``WRITE_ATTEMPTS``
        in all), like ekontrol does. Raises WriteError (``no_answer`` or ``rejected``).
        Odpowiedź z błędem albo jej brak ponawiamy po ``WRITE_RETRY_DELAY`` (razem
        ``WRITE_ATTEMPTS`` prób), tak jak ekontrol. Zgłasza WriteError (``no_answer`` albo
        ``rejected``).
        """
        request = write_request(start, data, src=self.address, dst=self.controller)
        last_error: Frame | None = None
        if self._last_write_at is not None:
            wait = self._last_write_at + WRITE_SPACING - self._clock()
            if wait > 0:
                await asyncio.sleep(wait)
        async with self._bus:
            for attempt in range(WRITE_ATTEMPTS):
                if attempt:
                    await asyncio.sleep(WRITE_RETRY_DELAY)
                self.stats.write_requests += 1
                frame = await self._transaction(request, Function.WRITE_RESPONSE, start)
                self._last_write_at = self._clock()
                if frame is None:
                    self.stats.write_timeouts += 1
                elif frame.is_error:
                    self.stats.write_errors += 1
                    last_error = frame
                else:
                    return frame
        if last_error is not None:
            raise WriteError("rejected", address=start, code=last_error.error_code)
        raise WriteError("no_answer", address=start)

    async def set_value(self, address: int, value: float) -> int | float | None:
        """Write one setting and confirm it by reading it back; returns the confirmed value.

        Zapis jednej nastawy z potwierdzeniem przez odczyt; zwraca potwierdzoną wartość.

        Only settings in ``WRITABLE``, within ``LIMITS``. Nothing is sent when the controller
        already has the value. Changes go one at a time; when a newer value for the same
        setting comes while this one waits, this one is skipped and None is returned (e.g. a
        box sends 41 and then 40 at once: seen on 2026-12-24). Raises WriteError.
        Tylko nastawy z ``WRITABLE``, w granicach ``LIMITS``. Nic nie jest wysyłane, gdy
        sterownik już ma tę wartość. Zmiany idą po kolei; gdy podczas czekania przyjdzie nowsza
        wartość tej samej nastawy, ta jest pomijana i zwracane jest None (np. pole wysyła 41,
        a zaraz potem 40: widziane 2026-12-24). Zgłasza WriteError.
        """
        try:
            self._check(address, value)
            number = self._newest[address] = self._newest.get(address, 0) + 1
            async with self._setting:
                if self._newest[address] != number:
                    self.stats.writes_superseded += 1
                    return None
                confirmed = await self._set_value(address, value)
        except WriteError as err:
            self.stats.writes_failed += 1
            self.stats.last_write_error = str(err)
            raise
        return confirmed

    def _check(self, address: int, value: float) -> None:
        store = self.listener.store
        if address not in WRITABLE or address not in store.registers:
            raise WriteError("not_allowed", address=address)
        if store.registers[address].kind is Kind.SCHEDULE:
            # Any set of the 24 hours / dowolny zestaw 24 godzin
            if value != int(value) or not 0 <= value <= ALL_HOURS:
                raise WriteError("out_of_range", address=address)
            return
        if address not in LIMITS:
            raise WriteError("not_allowed", address=address)
        minimum, maximum, step = LIMITS[address]
        if not minimum <= value <= maximum or (
            step and abs((value - minimum) / step - round((value - minimum) / step)) > 1e-6
        ):
            raise WriteError("out_of_range", address=address)
        for low, high in ORDERED:
            if address == low and (other := store.value(high)) is not None and value >= other:
                raise WriteError("min_not_below_max", address=address)
            if address == high and (other := store.value(low)) is not None and value <= other:
                raise WriteError("min_not_below_max", address=address)

    async def _set_value(self, address: int, value: float) -> int | float:
        store = self.listener.store
        register = store.registers[address]
        raw = register.raw_from_value(value)
        current = store.raw(address)
        if current is None:
            raise WriteError("no_data", address=address)
        if current == raw:
            return register.value_from_raw(raw)
        await self.write(address, register.raw_to_bytes(raw))
        for attempt in range(CONFIRM_ATTEMPTS):
            if attempt:
                await asyncio.sleep(CONFIRM_DELAY)
            frame = await self.read(address, register.size)
            if frame is not None and not frame.is_error and store.raw(address) == raw:
                self.stats.writes_confirmed += 1
                return register.value_from_raw(raw)
        raise WriteError("not_confirmed", address=address)

    async def poll_once(self) -> bool:
        """Read every block once; True if all answered / odczyt wszystkich bloków raz.

        Next to ekontrol the whole read starts only in a fresh window long enough for all
        blocks, so it stays in one gap (ekontrol repeats its next poll after every gap with
        our traffic). If the estimate is too short, the rest goes into the next window.
        Przy ekontrol cały odczyt zaczyna się dopiero w świeżym oknie, w którym zmieszczą się
        wszystkie bloki, żeby został w jednym odstępie (ekontrol powtarza następny odczyt po
        każdym odstępie z naszym ruchem). Gdy szacunek jest za krótki, reszta idzie w następnym.
        """
        self._windows = set()
        self._prev_sent = None
        if self.sync is not None:
            needed = len(self.blocks) * self.request_time + self.transaction
            await self.sync.wait_for_window(min(needed, 0.95 * self.sync.window_length))
        started = self._last_cycle_at = self._clock()
        complete = True
        for start, count in self.blocks:
            frame = await self.read(start, count)
            complete &= frame is not None and not frame.is_error
        self.stats.cycles += 1
        self.stats.last_cycle_seconds = self._clock() - started
        self.stats.last_cycle_complete = complete
        self.stats.last_cycle_windows = len(self._windows) if self.sync is not None else None
        return complete

    def reads_between_series(self) -> int | None:
        """How many of our reads fit between two ekontrol series, None if no series was heard.

        Ile naszych odczytów wypada między dwiema seriami ekontrol, None, gdy serii nie słychać.
        """
        if self.sync is None or self.sync.series_start is None:
            return None
        return max(0, math.ceil(self.sync.cycle_period / self.interval - 1e-6) - 1)

    def next_poll_at(self, now: float) -> float:
        """When the next full read is due / kiedy wypada następny pełny odczyt.

        ekontrol's full series reads the same blocks every ~56.6 s and the listener hears it,
        so the interval counts from the last full read by anyone: our reads are spread evenly
        between ekontrol's series (2 reads ~18.9 s apart for 20 s), on a grid from the series
        start, so waiting for a window does not add up, and a read that would come shortly
        before the next series is left to ekontrol. An interval not shorter than the
        series period means no reads at all. Without ekontrol (or its series): every
        ``interval`` seconds from our last read.
        Pełna seria ekontrol co ok. 56,6 s czyta te same bloki, a odbiornik ją słyszy, więc
        interwał liczy się od ostatniego pełnego odczytu, czyjegokolwiek: nasze odczyty
        rozkładają się równo między seriami ekontrol (przy 20 s 2 odczyty co ok. 18,9 s), na
        siatce od początku serii, więc czekanie na okno się nie sumuje, a odczyt, który
        wypadłby tuż przed następną serią, zostawiamy ekontrol. Interwał nie krótszy niż okres
        serii oznacza brak odczytów. Bez ekontrol (lub bez jego serii): co ``interval`` sekund
        od naszego ostatniego odczytu.
        """
        last = self._last_cycle_at
        sync = self.sync
        if sync is None or sync.series_start is None or not sync.ekontrol_present(now):
            return now if last is None else last + self.interval
        period = sync.cycle_period
        spacing = period / ((self.reads_between_series() or 0) + 1)
        grid = sync.last_full_read
        if grid is None:
            due = now if last is None else last + spacing
        elif last is None or last < grid:
            due = grid + spacing
        else:
            # The first grid point at least half a spacing after our last read
            # Pierwszy punkt siatki co najmniej pół odstępu po naszym ostatnim odczycie
            due = grid + spacing * (math.floor((last + spacing / 2 - grid) / spacing) + 1)
        for expected in (sync.series_start, sync.series_start + period):
            end = expected + sync.series_length + sync.event_guard
            if due > expected - spacing / 2 and now < end:
                return end  # ekontrol reads everything then / wtedy ekontrol odczyta wszystko
        return due

    async def run(self) -> None:
        """Poll on schedule until cancelled / odpytuj według harmonogramu do przerwania."""
        while True:
            now = self._clock()
            if self.sync is not None and self.sync.learning(now):
                await asyncio.sleep(0.2)  # its series must be known first / najpierw jego seria
                continue
            due = self.next_poll_at(now)
            if now < due:
                # Re-check now and then: ekontrol may come or go / co jakiś czas od nowa
                await asyncio.sleep(min(due - now, 1.0))
                continue
            try:
                await self.poll_once()
            except RuntimeError as err:  # listener stopped / odbiornik zatrzymany
                _LOGGER.debug("Polling stopped: %s", err)
                return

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
