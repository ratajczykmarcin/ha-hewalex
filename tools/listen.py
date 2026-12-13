#!/usr/bin/env python3
"""Live view of the integration's listener, optionally with its active polling.

Podgląd na żywo odbiornika integracji, opcjonalnie z jego aktywnym odpytywaniem.

Uses GecoListener (and Poller with EkontrolSync) exactly as the integration does. Without
--poll it ONLY LISTENS. With --poll it sends read requests in ekontrol's quiet windows and
prints bus health every minute, e.g. to measure collisions on the real bus.
Używa GecoListener (i Poller z EkontrolSync) dokładnie tak jak integracja. Bez --poll TYLKO
SŁUCHA. Z --poll wysyła zapytania odczytu w oknach ciszy ekontrol i co minutę wypisuje stan
magistrali, np. do pomiaru kolizji na prawdziwej magistrali.

Usage / Użycie:
    .venv/Scripts/python tools/listen.py                       # port 4196, until Ctrl+C
    .venv/Scripts/python tools/listen.py --duration 120        # stop after 2 min / koniec po 2 min
    .venv/Scripts/python tools/listen.py --source 192.168.1.10 # only from the converter
    .venv/Scripts/python tools/listen.py --all                 # also the first full cycle
    .venv/Scripts/python tools/listen.py --poll 192.168.2.102:4196 --i-know-this-transmits \\
        --duration 900 --quiet --record captures/poll-test.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sys
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import DEFAULT_PORT, GecoListener, Kind
from geco.poller import EkontrolSync, Poller


def describe(listener: GecoListener, address: int) -> str:
    """Register name and value with unit or option text / nazwa i wartość rejestru."""
    reg = listener.store.registers[address]
    value = listener.store.value(address)
    text = f"{value}"
    if reg.kind is Kind.ENUM and reg.options and value in reg.options:
        text = f"{value} ({reg.options[value]})"
    elif reg.kind in (Kind.BITS, Kind.SCHEDULE):
        text = f"0x{listener.store.raw(address):08X}"
    elif reg.unit:
        text = f"{value} {reg.unit}"
    return f"p{address} {reg.name} = {text}"


def make_printer(listener: GecoListener, print_all: bool) -> Callable[[set[int]], None]:
    """Callback printing register changes / callback wypisujący zmiany rejestrów."""
    seen_all = False

    def on_update(changed: set[int]) -> None:
        nonlocal seen_all
        stamp = datetime.now().strftime("%H:%M:%S")
        known = len(listener.store.values())
        total = len(listener.store.registers)
        if not seen_all and not print_all:
            # Do not flood the first cycle / nie zalewamy ekranu pierwszym cyklem
            print(f"{stamp} known registers / znane rejestry: {known}/{total}")
            seen_all = known == total
            return
        for address in sorted(changed):
            print(f"{stamp} {describe(listener, address)}")

    return on_update


def record_datagrams(listener: GecoListener, path: Path) -> Callable[[], None]:
    """Write every received datagram to a capture file / zapis datagramów do pliku nagrania."""
    handle = path.open("a", encoding="utf-8")
    feed = listener.feed

    def recording_feed(data: bytes, addr: tuple[str, int] | None = None) -> set[int]:
        stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        source = f"{addr[0]}:{addr[1]}" if addr else ""
        handle.write(json.dumps({"t": stamp, "src": source, "hex": data.hex()}) + "\n")
        handle.flush()
        return feed(data, addr)

    listener.feed = recording_feed  # type: ignore[method-assign]
    return handle.close


def health(listener: GecoListener, poller: Poller | None) -> str:
    """One line of bus health / jedna linia stanu magistrali."""
    stats = listener.stats
    line = (
        f"ekontrol repeats {stats.repeated_requests}, unanswered {stats.unanswered_requests}, "
        f"junk {stats.junk_bytes} B, crc {stats.crc_errors}"
    )
    if poller is not None:
        ours = poller.stats
        line += (
            f" | ours: cycles {ours.cycles}, requests {ours.requests}, answers {ours.responses}, "
            f"timeouts {ours.timeouts}, last cycle {ours.last_cycle_seconds or 0:.1f} s "
            f"in {ours.last_cycle_windows} gap(s)"
        )
        if (planned := poller.reads_between_series()) is not None:
            line += f", {planned} read(s) between ekontrol series"
    return line


async def run(listener: GecoListener, args: argparse.Namespace) -> Poller | None:
    await listener.start(args.bind, args.port)
    print(f"Listening on / nasłuch na {args.bind}:{listener.port}. Stop with Ctrl+C.")
    poller = None
    task = None
    if args.poll:
        host, _, port = args.poll.rpartition(":")
        phys, _, log = args.src.partition(":")
        poller = Poller(
            listener, (host, int(port)), interval=args.interval, sync=EkontrolSync(),
            address=(int(phys), int(log)),
        )  # fmt: skip
        task = asyncio.get_running_loop().create_task(poller.run())
        print(f"Polling {host}:{port} every {args.interval} s as {phys}/{log}")
    started = time.monotonic()
    try:
        while not args.duration or time.monotonic() - started < args.duration:
            await asyncio.sleep(min(60, args.duration or 60))
            print(f"{datetime.now():%H:%M:%S} {health(listener, poller)}")
    finally:
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            poller.close()  # type: ignore[union-attr]
        await listener.async_stop()
    return poller


def main() -> int:
    parser = argparse.ArgumentParser(description="Live register view / podgląd rejestrów na żywo")
    parser.add_argument("--bind", default="0.0.0.0", help="local address / adres lokalny")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP port")
    parser.add_argument("--source", help="accept only this IP / tylko z tego adresu IP")
    parser.add_argument("--duration", type=float, default=0, help="stop after N s / koniec po N s")
    parser.add_argument("--all", action="store_true", help="print the first cycle too")
    parser.add_argument("--quiet", action="store_true", help="no value changes, only health")
    parser.add_argument("--record", help="write received datagrams to this .jsonl file")
    parser.add_argument("--poll", help="poll the converter at IP:port / odpytuj konwerter")
    parser.add_argument("--interval", type=float, default=20, help="polling interval in s")
    parser.add_argument("--src", default="5:4", help="our physical:logical address")
    parser.add_argument(
        "--i-know-this-transmits", action="store_true", help="required with --poll / wymagane"
    )
    args = parser.parse_args()
    if args.poll and not args.i_know_this_transmits:
        print("--poll transmits to the bus. Add --i-know-this-transmits to run it.")
        return 2

    listener = GecoListener(source_host=args.source)
    if not args.quiet:
        listener.on_update = make_printer(listener, args.all)
    close_record = record_datagrams(listener, Path(args.record)) if args.record else None
    poller = None
    try:
        with contextlib.suppress(KeyboardInterrupt):
            poller = asyncio.run(run(listener, args))
    finally:
        if close_record is not None:
            close_record()
    print("\nBus statistics / statystyka magistrali:")
    print(json.dumps(listener.stats.as_dict(), indent=2))
    if poller is not None:
        print("Our polling / nasze odpytywanie:")
        print(json.dumps(poller.stats.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
