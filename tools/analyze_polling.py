#!/usr/bin/env python3
"""Analyze a recording of polling next to ekontrol: our reads against ekontrol's rhythm.

Analiza nagrania z odpytywaniem obok ekontrol: nasze odczyty na tle rytmu ekontrol.

For every master other than ekontrol (e.g. the integration at 5/4) it lists the full reads:
blocks, duration, how many gaps between ekontrol's register 76 polls they used, and when they
came after ekontrol's full series. It also counts ekontrol's repeated and unanswered requests
and foreign writes (e.g. from Node-RED). Only reads a file, never touches the bus.
Dla każdego mastera poza ekontrol (np. integracji 5/4) wypisuje pełne odczyty: bloki, czas,
ile odstępów między odczytami rej. 76 przez ekontrol zajęły i kiedy przyszły po pełnej serii
ekontrol. Liczy też powtórzone i bez odpowiedzi zapytania ekontrol oraz obce zapisy (np. z
Node-RED). Tylko czyta plik, nigdy nie dotyka magistrali.

Usage / Użycie:
    .venv/Scripts/python tools/analyze_polling.py captures/poll-20261213-live4.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import FrameParser
from geco.frame import Frame

EKONTROL = 1
REQUESTS = (0x40, 0x60)
ANSWERS = (0x50, 0x70)
CYCLE_BREAK = 5.0  # s between answers that starts a new read / przerwa = nowy odczyt


def load(path: Path) -> tuple[list[tuple[float, Frame]], list[str]]:
    """Frames with times, and undecodable datagrams / ramki z czasem i nierozpoznane datagramy."""
    parser = FrameParser()
    events: list[tuple[float, Frame]] = []
    bad: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        stamp = datetime.fromisoformat(record["t"]).timestamp()
        frames = parser.feed(bytes.fromhex(record["hex"]))
        if not frames:
            bad.append(f"{record['t'][11:23]} {record['hex']}")
        events.extend((stamp, frame) for frame in frames)
    return events, bad


def clock(stamp: float) -> str:
    return f"{datetime.fromtimestamp(stamp):%H:%M:%S}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze polling next to ekontrol")
    parser.add_argument("capture", type=Path, help="recording .jsonl / nagranie")
    events, bad = load(parser.parse_args().capture)
    if not events:
        print("No frames / brak ramek")
        return 1
    start = events[0][0]
    span = events[-1][0] - start
    print(f"span {span:.0f} s, frames {len(events)}, undecodable datagrams {len(bad)}")
    for line in bad:
        print(f"  undecodable / nierozpoznany: {line}")

    requests = Counter(
        (f.src_phys, f.src_log, hex(f.function)) for _, f in events if f.function in REQUESTS
    )
    answers = Counter(
        (f.dst_phys, f.dst_log, hex(f.function)) for _, f in events if f.function in ANSWERS
    )
    print("requests by (src phys, src log, function):", dict(requests))
    print("answers by (dst phys, dst log, function):", dict(answers))
    print("error answers:", sum(1 for _, f in events if f.is_error))

    series: list[float] = []  # starts of ekontrol's full series / początki serii ekontrol
    for stamp, f in events:
        first_block = f.src_phys == EKONTROL and f.function == 0x40 and f.start == 100
        if first_block and (not series or stamp - series[-1] > 10):
            series.append(stamp)
    polls = [
        s for s, f in events if f.src_phys == EKONTROL and f.function == 0x40 and f.start == 76
    ]

    masters = sorted({f.dst_phys for _, f in events if f.function in ANSWERS} - {EKONTROL})
    for master in masters:
        cycles: list[list[float]] = []
        for stamp, f in events:
            if f.function == 0x50 and f.dst_phys == master:
                if not cycles or stamp - cycles[-1][-1] > CYCLE_BREAK:
                    cycles.append([])
                cycles[-1].append(stamp)
        total = sum(len(c) for c in cycles)
        print(f"\nmaster {master}: {total} answers in {len(cycles)} reads")
        for cycle in cycles:
            first = cycle[0]
            gaps = len({sum(1 for p in polls if p <= stamp) for stamp in cycle})
            before = [s for s in series if s < first]
            after = [s for s in series if s > first]
            line = (
                f"  {clock(first)} blocks {len(cycle):2d} {cycle[-1] - first:4.2f} s, gaps {gaps}"
            )
            if before:
                line += f", +{first - before[-1]:4.1f} s after series"
            if after:
                line += f", {after[0] - first:4.1f} s before next"
            print(line)

    repeats = 0
    unanswered = 0
    last: tuple[float, tuple[int, int | None]] | None = None
    for index, (stamp, f) in enumerate(events):
        if f.src_phys != EKONTROL or f.function not in REQUESTS:
            continue
        key = (f.function, f.start)
        repeats += last is not None and last[1] == key and stamp - last[0] < 1.0
        last = (stamp, key)
        unanswered += not any(
            g.dst_phys == EKONTROL and g.function in ANSWERS and g.start == f.start
            and 0 <= later - stamp < 0.5
            for later, g in events[index + 1 : index + 6]
        )  # fmt: skip
    print(f"\nekontrol repeats: {repeats} ({repeats / max(span, 1) * 3600:.0f}/h)")
    print("ekontrol requests without answer:", unanswered)
    print("series starts:", [clock(s) for s in series])
    for stamp, f in events:
        if f.function in (0x60, 0x70) and EKONTROL not in (f.src_phys, f.dst_phys):
            print(
                f"  foreign write / obcy zapis {clock(stamp)}: {f.src_phys}->{f.dst_phys} {f.start}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
