#!/usr/bin/env python3
"""Replay a capture over UDP with the original timing, for testing the listener.

Odtwarza nagranie przez UDP z oryginalnym taktowaniem, do testowania odbiornika.

WARNING: never point it at the RS485 converter - it would put the recorded frames
(including writes!) on the bus. By default only loopback targets are allowed.
UWAGA: nigdy nie kieruj go na konwerter RS485 - wysłałby nagrane ramki (także zapisy!)
na magistralę. Domyślnie dozwolone są tylko adresy pętli zwrotnej (localhost).

Usage / Użycie:
    .venv/Scripts/python tools/replay.py FILE.jsonl              # real time / czas rzeczywisty
    .venv/Scripts/python tools/replay.py FILE.jsonl --speed 10   # 10x faster / 10x szybciej
    .venv/Scripts/python tools/replay.py FILE.jsonl --speed 0    # no delays / bez przerw
    .venv/Scripts/python tools/replay.py FILE.jsonl --from 21:43:30 --to 21:47:30 --loop
    .venv/Scripts/python tools/replay.py FILE.jsonl --host 192.168.1.50 --allow-remote  # test HA
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import socket
import sys
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

Record = tuple[float, bytes]  # (timestamp, datagram) / (czas, datagram)


def load_records(path: Path, start: str | None = None, end: str | None = None) -> list[Record]:
    """Read datagrams from a capture, optionally only HH:MM:SS start..end.

    Czyta datagramy z nagrania, opcjonalnie tylko z przedziału HH:MM:SS start..end.
    """
    records: list[Record] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            clock = item["t"][11:19]
            if (start and clock < start) or (end and clock > end):
                continue
            stamp = datetime.fromisoformat(item["t"]).timestamp()
            records.append((stamp, bytes.fromhex(item["hex"])))
    return records


def is_loopback(host: str) -> bool:
    """True if the host resolves to a loopback address / prawda dla adresu pętli zwrotnej."""
    try:
        return ipaddress.ip_address(socket.gethostbyname(host)).is_loopback
    except OSError, ValueError:
        return False


async def replay(records: Iterable[Record], host: str, port: int, speed: float = 1.0) -> int:
    """Send datagrams keeping their relative timing divided by speed (0 = no delays).

    Wysyła datagramy z zachowaniem odstępów podzielonych przez speed (0 = bez przerw).
    Returns the number of datagrams sent / zwraca liczbę wysłanych datagramów.
    """
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        asyncio.DatagramProtocol, remote_addr=(host, port)
    )
    sent = 0
    try:
        first: float | None = None
        started = loop.time()
        for stamp, data in records:
            if first is None:
                first = stamp
            if speed > 0:
                delay = started + (stamp - first) / speed - loop.time()
                await asyncio.sleep(max(delay, 0))
            else:
                await asyncio.sleep(0)  # let the receiver run / niech odbiorca też działa
            transport.sendto(data)
            sent += 1
    finally:
        transport.close()
    return sent


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Replay a capture over UDP / odtwarzanie nagrania przez UDP"
    )
    parser.add_argument("file", help="capture .jsonl / plik nagrania")
    parser.add_argument("--host", default="127.0.0.1", help="target / adres docelowy")
    parser.add_argument("--port", type=int, default=4196, help="target port / port docelowy")
    parser.add_argument(
        "--speed", type=float, default=1.0, help="time scale, 0 = no delays / przyspieszenie"
    )
    parser.add_argument("--from", dest="start", help="start HH:MM:SS / początek")
    parser.add_argument("--to", dest="end", help="end HH:MM:SS / koniec")
    parser.add_argument("--loop", action="store_true", help="repeat forever / powtarzaj w kółko")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="allow a non-loopback target (NEVER the converter) / pozwól na adres zdalny "
        "(NIGDY konwerter)",
    )
    args = parser.parse_args()

    if not args.allow_remote and not is_loopback(args.host):
        print(
            f"Refusing to send to {args.host}: not a loopback address. Use --allow-remote for a "
            "test Home Assistant, NEVER for the RS485 converter.\n"
            f"Odmowa wysłania na {args.host}: to nie localhost. Dla testowego HA użyj "
            "--allow-remote, NIGDY dla konwertera RS485."
        )
        return 2

    records = load_records(Path(args.file), args.start, args.end)
    if not records:
        print("No datagrams in the given range / brak datagramów w podanym zakresie")
        return 1
    span = records[-1][0] - records[0][0]
    print(
        f"Replaying {len(records)} datagrams ({span:.0f} s of capture) to {args.host}:{args.port}"
        f", speed {args.speed or 'max'}. Stop with Ctrl+C / zatrzymaj Ctrl+C."
    )
    try:
        while True:
            sent = asyncio.run(replay(records, args.host, args.port, args.speed))
            print(f"Sent / wysłano {sent} datagrams")
            if not args.loop:
                break
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
