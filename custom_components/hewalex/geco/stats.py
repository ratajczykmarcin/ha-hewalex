"""Bus statistics: traffic counters and bus health indicators.

Statystyki magistrali: liczniki ruchu i wskaźniki „zdrowia” magistrali.

Health indicators come from the 2026-12-09/10 experiments: when a second master (Node-RED)
transmits, ekontrol repeats requests although the converter saw a valid response (collisions).
With one master there are no repeats at all, so ``repeated_requests`` > 0 means trouble.
Wskaźniki zdrowia pochodzą z eksperymentów 2026-12-09/10: gdy nadaje drugi master (Node-RED),
ekontrol powtarza zapytania, choć konwerter widział poprawną odpowiedź (kolizje).
Przy jednym masterze powtórzeń nie ma wcale, więc ``repeated_requests`` > 0 oznacza kłopot.

Only frames received from the converter are visible: requests sent by the converter itself
(e.g. by Node-RED) are not, only the controller's responses to them.
Widoczne są tylko ramki odebrane przez konwerter: zapytań nadawanych przez sam konwerter
(np. przez Node-RED) nie widać, tylko odpowiedzi sterownika na nie.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .frame import FRAME_TYPE_NORMAL, Frame, Function

# The same request again within this time counts as a repeat (ekontrol retries after ~0.4 s,
# its fastest regular poll, register 76, comes every ~3.1 s).
# To samo zapytanie ponownie w tym czasie liczy się jako powtórzenie (ekontrol ponawia po ok.
# 0,4 s, a jego najczęstszy zwykły odczyt, rejestr 76, jest co ok. 3,1 s).
REPEAT_WINDOW = 1.0

# Limit of tracked request kinds, protects memory / limit śledzonych rodzajów zapytań (pamięć)
MAX_BLOCKS = 256

_REQUESTS = (Function.READ_REQUEST, Function.WRITE_REQUEST)
_RESPONSES = (Function.READ_RESPONSE, Function.WRITE_RESPONSE)

# (src_phys, dst_phys, function, start, count)
BlockKey = tuple[int, int, int, int | None, int | None]


@dataclass
class BlockTiming:
    """How often one kind of frame is seen / jak często widać dany rodzaj ramki."""

    count: int = 0
    first: float = 0.0
    last: float = 0.0
    min_interval: float | None = None
    max_interval: float | None = None

    def add(self, now: float) -> None:
        if self.count:
            interval = now - self.last
            if self.min_interval is None or interval < self.min_interval:
                self.min_interval = interval
            if self.max_interval is None or interval > self.max_interval:
                self.max_interval = interval
        else:
            self.first = now
        self.count += 1
        self.last = now

    @property
    def avg_interval(self) -> float | None:
        """Average interval in seconds / średni odstęp w sekundach."""
        return (self.last - self.first) / (self.count - 1) if self.count > 1 else None


@dataclass
class _Pending:
    key: tuple[int, int, int | None, int | None]  # dst_phys, function, start, count
    at: float
    answered: bool = False


@dataclass
class BusStats:
    """Counters of everything seen on the bus / liczniki wszystkiego, co widać na magistrali."""

    datagrams: int = 0
    bytes: int = 0
    ignored_datagrams: int = 0  # wrong source address / zły adres źródła
    frames: int = 0
    junk_bytes: int = 0
    crc_errors: int = 0
    unknown_type_frames: int = 0  # header byte 3 != 0x84 / bajt 3 nagłówka != 0x84
    error_responses: int = 0  # status 0xC0
    repeated_requests: int = 0
    unanswered_requests: int = 0
    requests_by_src: Counter[int] = field(default_factory=Counter)
    responses_by_dst: Counter[int] = field(default_factory=Counter)
    blocks: dict[BlockKey, BlockTiming] = field(default_factory=dict)
    first_at: float | None = None
    last_datagram_at: float | None = None
    last_frame_at: float | None = None
    _pending: dict[int, _Pending] = field(default_factory=dict, repr=False)

    def add_datagram(self, size: int, now: float) -> None:
        """Count one received datagram / liczy jeden odebrany datagram."""
        if self.first_at is None:
            self.first_at = now
        self.datagrams += 1
        self.bytes += size
        self.last_datagram_at = now

    def add_frame(self, frame: Frame, now: float) -> None:
        """Count one valid frame / liczy jedną poprawną ramkę."""
        self.frames += 1
        self.last_frame_at = now
        if frame.frame_type != FRAME_TYPE_NORMAL:
            self.unknown_type_frames += 1
            return
        if frame.is_error:
            self.error_responses += 1

        key: BlockKey = (frame.src_phys, frame.dst_phys, frame.function or 0, frame.start, None)
        if not frame.is_error:
            key = (*key[:4], frame.count)
        timing = self.blocks.get(key)
        if timing is None and len(self.blocks) < MAX_BLOCKS:
            timing = self.blocks[key] = BlockTiming()
        if timing is not None:
            timing.add(now)

        if frame.function in _REQUESTS:
            self._request(frame, now)
        elif frame.function in _RESPONSES:
            self._response(frame)

    def _request(self, frame: Frame, now: float) -> None:
        self.requests_by_src[frame.src_phys] += 1
        key = (frame.dst_phys, frame.function or 0, frame.start, frame.count)
        previous = self._pending.get(frame.src_phys)
        if previous is not None:
            if not previous.answered:
                self.unanswered_requests += 1
            if previous.key == key and now - previous.at < REPEAT_WINDOW:
                self.repeated_requests += 1
        self._pending[frame.src_phys] = _Pending(key, now)

    def _response(self, frame: Frame) -> None:
        self.responses_by_dst[frame.dst_phys] += 1
        pending = self._pending.get(frame.dst_phys)
        if pending is None:
            return
        dst, function, start, _count = pending.key
        if (
            dst == frame.src_phys
            and function + 0x10 == frame.function
            and (frame.is_error or frame.start == start)
        ):
            pending.answered = True

    def as_dict(self, now: float | None = None) -> dict[str, Any]:
        """Plain data for diagnostics / proste dane do diagnostyki."""
        elapsed = None
        if self.first_at is not None and self.last_datagram_at is not None:
            elapsed = round(self.last_datagram_at - self.first_at, 1)
        result: dict[str, Any] = {
            "elapsed_s": elapsed,
            "datagrams": self.datagrams,
            "bytes": self.bytes,
            "ignored_datagrams": self.ignored_datagrams,
            "frames": self.frames,
            "junk_bytes": self.junk_bytes,
            "crc_errors": self.crc_errors,
            "unknown_type_frames": self.unknown_type_frames,
            "error_responses": self.error_responses,
            "repeated_requests": self.repeated_requests,
            "unanswered_requests": self.unanswered_requests,
            "requests_by_src": dict(sorted(self.requests_by_src.items())),
            "responses_by_dst": dict(sorted(self.responses_by_dst.items())),
        }
        if now is not None and self.last_frame_at is not None:
            result["seconds_since_last_frame"] = round(now - self.last_frame_at, 1)
        return result
