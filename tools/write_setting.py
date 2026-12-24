#!/usr/bin/env python3
"""Write ONE setting the way the integration does, and watch the bus (test of writing settings).

Zapis JEDNEJ nastawy tak, jak robi to integracja, z obserwacją magistrali (test zapisu nastaw).

Uses GecoListener, EkontrolSync and Poller.set_value exactly as the integration. Nothing is
sent until ekontrol's timing is learned and the current value is known from ekontrol's own
reads. Then the setting is written in a quiet window, confirmed by reading it back, and the bus
is watched further (ekontrol's next full read should show the new value, without repeated
requests). With --restore the previous value is written back afterwards. Only settings on the
integration's list (geco.limits.WRITABLE), within their range. Everything received is recorded.
Używa GecoListener, EkontrolSync i Poller.set_value dokładnie tak jak integracja. Nic nie jest
wysyłane, dopóki rytm ekontrol nie jest poznany, a bieżąca wartość znana z odczytów ekontrol.
Potem nastawa jest zapisywana w oknie ciszy, potwierdzana odczytem, a magistrala obserwowana
dalej (następny pełny odczyt ekontrol powinien pokazać nową wartość, bez powtórzeń zapytań).
Z --restore poprzednia wartość jest potem przywracana. Tylko nastawy z listy integracji
(geco.limits.WRITABLE), w ich zakresie. Wszystko, co przyjdzie, jest nagrywane.

Usage / Użycie (other writers, e.g. Node-RED, must be off / inne zapisy, np. Node-RED, wyłączone):
    .venv/Scripts/python tools/write_setting.py --converter 192.168.2.102:4196 \\
        --register 1072 --value 41 --restore --i-know-this-transmits
Options: --src 5:4 (our physical:logical address), --port 4196 (where the bus traffic comes),
--source IP (accept only this sender), --wait 120, --after 70 (seconds), --out captures
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import DEFAULT_PORT, Frame, Function, GecoListener
from geco.poller import EKONTROL_PHYS, EkontrolSync, Poller, WriteError
from listen import record_datagrams


def _address(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":")
    return host, int(port)


def _pair(text: str) -> tuple[int, int]:
    phys, _, log = text.partition(":")
    return int(phys), int(log)


async def _wait_ready(
    listener: GecoListener, sync: EkontrolSync, address: int, wait: float
) -> bool:
    """Wait (sending nothing) until ekontrol is learned and the value is known.

    Czeka (nic nie wysyłając), aż rytm ekontrol będzie poznany, a wartość znana.
    """
    started = time.monotonic()
    while time.monotonic() - started < wait:
        if not sync.learning(time.monotonic()) and listener.store.raw(address) is not None:
            return True
        await asyncio.sleep(0.5)
    return False


async def _write(poller: Poller, address: int, value: float, unit: str) -> bool:
    started = time.monotonic()
    try:
        confirmed = await poller.set_value(address, value)
    except WriteError as err:
        print(f"WRITE FAILED / ZAPIS NIEUDANY: {err} (reason {err.reason})")
        return False
    print(f"Written and confirmed / zapisane i potwierdzone: {confirmed} {unit} "
          f"in {time.monotonic() - started:.2f} s")  # fmt: skip
    return True


async def run(args: argparse.Namespace) -> int:
    listener = GecoListener(source_host=args.source)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / datetime.now().strftime("write-%Y%m%d-%H%M%S.jsonl")
    close_record = record_datagrams(listener, out_path)
    register = listener.store.registers[args.register]
    unit = register.unit or ""
    # ekontrol's reads covering the register: (time, value then) / odczyty ekontrol rejestru
    ekontrol_reads: list[tuple[float, float | int | None]] = []

    def watch(frame: Frame, now: float) -> None:
        if (
            frame.function == Function.READ_RESPONSE
            and frame.dst_phys == EKONTROL_PHYS
            and frame.start is not None
            and frame.start <= args.register < frame.start + len(frame.data)
        ):
            ekontrol_reads.append((now, listener.store.value(args.register)))

    remove_watch = listener.add_frame_handler(watch)
    sync = EkontrolSync()
    poller = Poller(listener, _address(args.converter), sync=sync, address=_pair(args.src))
    await listener.start("0.0.0.0", args.port)
    print(f"Listening on port {args.port}, recording to {out_path}")
    print(f"Register {args.register} ({register.name}); learning ekontrol, nothing sent yet...")
    result = 1
    try:
        if not await _wait_ready(listener, sync, args.register, args.wait):
            print("ekontrol not learned or value unknown in time; nothing sent / nic nie wysłano")
            return 1
        before = listener.store.value(args.register)
        present = sync.ekontrol_present(time.monotonic())
        print(f"Current value / bieżąca wartość: {before} {unit}; ekontrol "
              f"{'present / jest' if present else 'absent / brak'}")  # fmt: skip
        if before == args.value:
            print("Already set, nothing sent / już ustawione, nic nie wysłano")
            return 0
        bus = listener.stats
        repeats, unanswered = bus.repeated_requests, bus.unanswered_requests
        written_at = time.monotonic()
        if not await _write(poller, args.register, args.value, unit):
            return 1
        result = 0
        print(f"Watching {args.after} s / obserwacja {args.after} s...")
        await asyncio.sleep(args.after)
        after_write = [(t - written_at, v) for t, v in ekontrol_reads if t > written_at]
        print(f"ekontrol reads of the register since the write / odczyty ekontrol: "
              f"{[(round(t, 1), v) for t, v in after_write]}")  # fmt: skip
        if args.restore:
            print(f"Restoring / przywracanie: {before} {unit}")
            if not await _write(poller, args.register, before, unit):  # type: ignore[arg-type]
                result = 1
            await asyncio.sleep(10)
        print(f"ekontrol repeated requests / powtórzenia zapytań ekontrol: "
              f"{bus.repeated_requests - repeats}, unanswered / bez odpowiedzi: "
              f"{bus.unanswered_requests - unanswered}")  # fmt: skip
    finally:
        remove_watch()
        poller.close()
        await listener.async_stop()
        close_record()
        print("Our requests / nasze zapytania:")
        print(json.dumps(poller.stats.as_dict(), indent=2))
        print(f"Saved / zapisano: {out_path}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Write one setting and watch the bus")
    parser.add_argument("--converter", required=True, help="converter IP:port (Device Port)")
    parser.add_argument("--register", type=int, required=True, help="register, e.g. 1072")
    parser.add_argument("--value", type=float, required=True, help="new value, e.g. 41")
    parser.add_argument("--restore", action="store_true", help="write the old value back after")
    parser.add_argument("--src", default="5:4", help="our physical:logical address / nasz adres")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="local UDP port")
    parser.add_argument("--source", help="accept only this sender IP / tylko z tego adresu")
    parser.add_argument("--wait", type=float, default=120, help="max s to learn / maks. sekund")
    parser.add_argument("--after", type=float, default=70, help="s to watch after / sekund po")
    parser.add_argument("--out", default="captures", help="folder for the recording")
    parser.add_argument(
        "--i-know-this-transmits",
        action="store_true",
        help="required: this writes a setting of the controller / wymagane: zapisuje nastawę",
    )
    args = parser.parse_args()
    if not args.i_know_this_transmits:
        print("This tool writes to the controller. Add --i-know-this-transmits to run it.")
        return 2
    with contextlib.suppress(KeyboardInterrupt):
        return asyncio.run(run(args))
    return 1


if __name__ == "__main__":
    sys.exit(main())
