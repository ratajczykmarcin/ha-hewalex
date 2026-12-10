#!/usr/bin/env python3
"""Live view of the integration's listener: prints register changes as they arrive.

Podgląd na żywo odbiornika integracji: wypisuje zmiany rejestrów, gdy tylko nadejdą.

Uses GecoListener exactly as the integration will. ONLY LISTENS, never sends.
Używa GecoListener dokładnie tak, jak będzie go używać integracja. TYLKO SŁUCHA, nic nie wysyła.

Usage / Użycie:
    .venv/Scripts/python tools/listen.py                       # port 4196, until Ctrl+C
    .venv/Scripts/python tools/listen.py --duration 120        # stop after 2 min / koniec po 2 min
    .venv/Scripts/python tools/listen.py --source 192.168.1.10 # only from the converter
    .venv/Scripts/python tools/listen.py --all                 # also the first full cycle
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import DEFAULT_PORT, GecoListener, Kind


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


async def run(listener: GecoListener, args: argparse.Namespace) -> None:
    await listener.start(args.bind, args.port)
    print(f"Listening on / nasłuch na {args.bind}:{listener.port}. Stop with Ctrl+C.")
    try:
        if args.duration:
            await asyncio.sleep(args.duration)
        else:
            while True:
                await asyncio.sleep(3600)
    finally:
        listener.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description="Live register view / podgląd rejestrów na żywo")
    parser.add_argument("--bind", default="0.0.0.0", help="local address / adres lokalny")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP port")
    parser.add_argument("--source", help="accept only this IP / tylko z tego adresu IP")
    parser.add_argument("--duration", type=float, default=0, help="stop after N s / koniec po N s")
    parser.add_argument("--all", action="store_true", help="print the first cycle too")
    args = parser.parse_args()

    listener = GecoListener(source_host=args.source)
    listener.on_update = make_printer(listener, args.all)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run(listener, args))
    print("\nBus statistics / statystyka magistrali:")
    print(json.dumps(listener.stats.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
