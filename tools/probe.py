#!/usr/bin/env python3
"""Converter test: send ONE read request and watch where the bus traffic goes.

Test konwertera: wysyła JEDNO zapytanie odczytu i obserwuje, dokąd płynie ruch z magistrali.

It answers the question: when someone else sends to the converter, does it keep sending to its
configured destination (Home Assistant with Node-RED), or does it switch to the last sender
("Dest. Mode: Dynamic")? It only ever sends a read request (function 0x40), never a write,
and waits for a quiet window after ekontrol's register 76 poll.
Odpowiada na pytanie: gdy ktoś inny nada do konwertera, czy dalej wysyła on do ustawionego
odbiorcy (Home Assistant z Node-RED), czy przełącza się na ostatniego nadawcę („Dest. Mode:
Dynamic”)? Wysyła wyłącznie zapytanie odczytu (funkcja 0x40), nigdy zapis, i czeka na okno
ciszy po odczycie rejestru 76 przez ekontrol.

Usage / Użycie (Node-RED must not send queries meanwhile / Node-RED nie może w tym czasie pytać):
    .venv/Scripts/python tools/probe.py --converter 192.168.2.102:4196 --i-know-this-transmits
Options: --src 5:4 (our physical:logical address), --block 100 --count 60, --listen-port 4196,
--before 15 --after 30 (seconds of watching), --out captures
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import Frame, FrameParser, Function
from geco.poller import TRANSACTION, EkontrolSync, read_request


def _address(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":")
    return host, int(port)


def _pair(text: str) -> tuple[int, int]:
    phys, _, log = text.partition(":")
    return int(phys), int(log)


class Probe(asyncio.DatagramProtocol):
    """Records every datagram with its source / zapisuje każdy datagram ze źródłem."""

    def __init__(self, sync: EkontrolSync, our: tuple[int, int], out_file) -> None:
        self.sync = sync
        self.our = our
        self.out_file = out_file
        self.parsers: dict[str, FrameParser] = {}
        self.events: list[tuple[float, str, list[Frame]]] = []  # (time, source ip, frames)
        self.loop = asyncio.get_running_loop()

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        now = self.loop.time()
        source = addr[0]
        frames = self.parsers.setdefault(source, FrameParser()).feed(data)
        for frame in frames:
            self.sync.observe(frame, now)
        self.events.append((now, source, frames))
        stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        record = {"t": stamp, "src": f"{addr[0]}:{addr[1]}", "hex": data.hex()}
        self.out_file.write(json.dumps(record) + "\n")
        self.out_file.flush()
        for frame in frames:
            if (frame.dst_phys, frame.dst_log) == self.our:
                print(f"  ANSWER for us from {source}: {frame.describe()}")


def _summary(events: list, start: float, end: float) -> Counter:
    return Counter(source for when, source, _ in events if start <= when < end)


async def run(args: argparse.Namespace) -> int:
    loop = asyncio.get_running_loop()
    our = _pair(args.src)
    converter = _address(args.converter)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / datetime.now().strftime("probe-%Y%m%d-%H%M%S.jsonl")
    sync = EkontrolSync()
    with out_path.open("w", encoding="utf-8") as out_file:
        probe = Probe(sync, our, out_file)
        transport, _ = await loop.create_datagram_endpoint(
            lambda: probe, local_addr=("0.0.0.0", args.listen_port)
        )
        began = loop.time()
        print(f"Listening on port {args.listen_port}; watching {args.before} s before sending...")
        await asyncio.sleep(args.before)
        print(f"Sources so far / źródła dotąd: {dict(_summary(probe.events, began, loop.time()))}")
        if not probe.events and not args.allow_silent:
            # We could not see the result anyway, and could not time the request
            # I tak nie zobaczylibyśmy wyniku, a zapytania nie da się zgrać w czasie
            print(
                "No traffic received, nothing sent. Check that the bus traffic reaches this port "
                "(or add --allow-silent).\nBrak ruchu, nic nie wysłano. Sprawdź, czy ruch z "
                "magistrali dociera na ten port (albo dodaj --allow-silent)."
            )
            transport.close()
            return 1
        if not sync.ekontrol_present(loop.time()):
            print("No ekontrol traffic seen; sending on a quiet bus / brak ruchu ekontrol")
        try:
            async with asyncio.timeout(15):
                await sync.wait_for_window(TRANSACTION)
        except TimeoutError:
            print("No quiet window within 15 s, nothing sent / brak okna ciszy, nic nie wysłano")
            transport.close()
            return 1
        request = read_request(args.block, args.count, src=our)
        sent = loop.time()
        transport.sendto(request, converter)
        print(
            f"SENT read request start={args.block} count={args.count} as {our[0]}/{our[1]} "
            f"to {converter[0]}:{converter[1]} at +{sent - began:.1f} s"
        )
        await asyncio.sleep(args.after)
        transport.close()
        ended = loop.time()

    before = _summary(probe.events, began, sent)
    after = _summary(probe.events, sent, ended)
    answers = [
        (when - sent, source)
        for when, source, frames in probe.events
        if any((frame.dst_phys, frame.dst_log) == our for frame in frames)
    ]
    last_seen = {source: when for when, source, _ in probe.events}
    print("\n=== Result / wynik ===")
    print(f"Datagrams before sending, by source / przed wysłaniem: {dict(before)}")
    print(f"Datagrams after sending, by source / po wysłaniu:      {dict(after)}")
    for source, when in sorted(last_seen.items()):
        print(f"  last datagram from {source}: {ended - when:.1f} s before the end")
    if answers:
        for delay, source in answers:
            print(f"Answer to our request: {delay * 1000:.0f} ms after sending, from {source}")
    else:
        print("No answer to our request / brak odpowiedzi na nasze zapytanie")
    controller_frames = sum(
        1 for when, _, frames in probe.events if when >= sent for f in frames
        if f.function == Function.READ_RESPONSE
    )  # fmt: skip
    print(f"Controller answers after sending / odpowiedzi po wysłaniu: {controller_frames}")
    print(f"Saved / zapisano: {out_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Send one read request and watch the traffic")
    parser.add_argument("--converter", required=True, help="converter IP:port (Device Port)")
    parser.add_argument("--src", default="5:4", help="our physical:logical address / nasz adres")
    parser.add_argument("--block", type=int, default=100, help="first register / pierwszy rejestr")
    parser.add_argument("--count", type=int, default=60, help="bytes to read / liczba bajtów")
    parser.add_argument("--listen-port", type=int, default=4196, help="local port / port lokalny")
    parser.add_argument("--before", type=float, default=15, help="seconds before / sekundy przed")
    parser.add_argument("--after", type=float, default=30, help="seconds after / sekundy po")
    parser.add_argument("--out", default="captures", help="folder for the recording")
    parser.add_argument(
        "--allow-silent",
        action="store_true",
        help="send even if no traffic was seen (no ekontrol) / nadaj mimo braku ruchu",
    )
    parser.add_argument(
        "--i-know-this-transmits",
        action="store_true",
        help="required: this sends one frame to the bus / wymagane: nadaje jedną ramkę",
    )
    args = parser.parse_args()
    if not args.i_know_this_transmits:
        print("This tool transmits to the bus. Add --i-know-this-transmits to run it.")
        return 2
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
