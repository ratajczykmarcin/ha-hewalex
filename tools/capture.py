#!/usr/bin/env python3
"""Passive capture of Hewalex GECO (RS485) traffic forwarded over UDP.

Pasywne nagrywanie ruchu Hewalex GECO (RS485) przesyłanego przez UDP.

The script ONLY LISTENS - it never sends anything to the converter or the bus.
Skrypt TYLKO SŁUCHA - nigdy nic nie wysyła do konwertera ani na magistralę.

Every received datagram is appended to a JSON Lines file (raw hex + timestamp),
the frames found in it are printed, and a statistics summary is written on exit.
Każdy odebrany datagram jest dopisywany do pliku JSON Lines (surowy hex + czas),
znalezione w nim ramki są wypisywane, a przy zakończeniu zapisywana jest statystyka.

Optionally a second port receives reference JSON (values decoded by Node-RED).
Opcjonalnie drugi port odbiera referencyjny JSON (wartości zdekodowane przez Node-RED).

Frames are decoded by the integration's own library (custom_components/hewalex/geco).
Ramki dekoduje biblioteka samej integracji (custom_components/hewalex/geco).

Usage / Użycie:
    .venv/Scripts/python tools/capture.py                  # port 4196, folder captures/
    .venv/Scripts/python tools/capture.py --duration 900   # stop after 15 min / koniec po 15 min
    .venv/Scripts/python tools/capture.py --ref-port 4197  # + reference JSON / + JSON wzorcowy
"""

from __future__ import annotations

import argparse
import json
import selectors
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import BusStats, Frame, FrameParser

FUNCTION_NAMES = {0x40: "READ_REQ", 0x50: "READ_RSP", 0x60: "WRITE_REQ", 0x70: "WRITE_RSP"}


class Recorder:
    """Stream parser and bus statistics for a sequence of datagrams.

    Parser strumieniowy i statystyka magistrali dla kolejnych datagramów.
    """

    def __init__(self) -> None:
        self.parser = FrameParser()
        self.stats = BusStats()
        self.multi_frame_datagrams = 0
        self.reference_messages = 0

    def add(self, data: bytes, now: float) -> list[Frame]:
        """Process one datagram, return its frames / przetwarza datagram, zwraca jego ramki."""
        self.stats.add_datagram(len(data), now)
        frames = self.parser.feed(data)
        for frame in frames:
            self.stats.add_frame(frame, now)
        if len(frames) > 1:
            self.multi_frame_datagrams += 1
        self.stats.junk_bytes = self.parser.junk_bytes
        self.stats.crc_errors = self.parser.crc_errors
        return frames

    def report(self) -> str:
        """Text summary / podsumowanie tekstowe."""
        stats = self.stats
        elapsed = 0.0
        if stats.first_at is not None and stats.last_datagram_at is not None:
            elapsed = stats.last_datagram_at - stats.first_at
        lines = [
            f"Capture time / czas nagrania: {elapsed:.0f} s",
            f"Datagrams / datagramy: {stats.datagrams}",
            f"Frames / ramki: {stats.frames}",
            f"Multi-frame datagrams / datagramy z wieloma ramkami: {self.multi_frame_datagrams}",
            f"Junk bytes / bajty poza ramkami: {stats.junk_bytes}",
            f"CRC16 errors / błędy CRC16: {stats.crc_errors}",
            f"Unknown frame types / nieznane typy ramek: {stats.unknown_type_frames}",
            f"Error responses / odpowiedzi z błędem: {stats.error_responses}",
            f"Repeated requests (collisions?) / powtórzone zapytania (kolizje?): "
            f"{stats.repeated_requests}",
            f"Unanswered requests / zapytania bez odpowiedzi: {stats.unanswered_requests}",
            f"Requests by source / zapytania według nadawcy: {dict(stats.requests_by_src)}",
            f"Responses by destination / odpowiedzi według adresata: "
            f"{dict(stats.responses_by_dst)}",
            f"Reference JSON messages / komunikaty JSON referencyjne: {self.reference_messages}",
            "",
            f"{'src':>3} {'dst':>3} {'func':<9} {'start':>5} {'count':>5} {'n':>5} "
            f"{'avg_s':>7} {'min_s':>7} {'max_s':>7}",
        ]

        def seconds(value: float | None) -> str:
            return f"{value:7.1f}" if value is not None else f"{'-':>7}"

        for key in sorted(stats.blocks, key=lambda k: (k[2], k[3] or 0, k[0])):
            timing = stats.blocks[key]
            src, dst, function, start, count = key
            name = FUNCTION_NAMES.get(function, f"0x{function:02X}")
            lines.append(
                f"{src:>3} {dst:>3} {name:<9} {start if start is not None else '-':>5} "
                f"{count if count is not None else '-':>5} {timing.count:>5} "
                f"{seconds(timing.avg_interval)} {seconds(timing.min_interval)} "
                f"{seconds(timing.max_interval)}"
            )
        return "\n".join(lines)


def open_socket(bind: str, port: int) -> socket.socket:
    """Open a non-blocking UDP socket / otwiera nieblokujące gniazdo UDP."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((bind, port))
    sock.setblocking(False)
    return sock


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Passive Hewalex GECO UDP capture (never sends) / "
        "pasywne nagrywanie ruchu Hewalex GECO (nic nie wysyła)"
    )
    parser.add_argument("--bind", default="0.0.0.0", help="local address / adres lokalny")
    parser.add_argument(
        "--port", type=int, default=4196, help="raw frames port / port surowych ramek"
    )
    parser.add_argument(
        "--ref-port",
        type=int,
        default=0,
        help="reference JSON port, 0 = off / port JSON wzorcowego",
    )
    parser.add_argument("--out", default="captures", help="output folder / folder wyników")
    parser.add_argument(
        "--duration", type=float, default=0, help="stop after N s, 0 = Ctrl+C / zakończ po N s"
    )
    parser.add_argument("--quiet", action="store_true", help="statistics only / tylko statystyka")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("capture-%Y%m%d-%H%M%S")
    raw_path = out_dir / f"{name}.jsonl"
    ref_path = out_dir / f"{name}-ref.jsonl"
    stats_path = out_dir / f"{name}-stats.txt"

    selector = selectors.DefaultSelector()
    selector.register(open_socket(args.bind, args.port), selectors.EVENT_READ, "raw")
    if args.ref_port:
        selector.register(open_socket(args.bind, args.ref_port), selectors.EVENT_READ, "ref")

    print(
        f"Listening on / nasłuch na {args.bind}:{args.port}"
        + (f" (+ reference JSON on {args.ref_port})" if args.ref_port else "")
    )
    print(f"Writing / zapis do {raw_path}. Stop with Ctrl+C / zatrzymaj Ctrl+C.")

    recorder = Recorder()
    started = time.monotonic()
    raw_file = raw_path.open("a", encoding="utf-8")
    ref_file = ref_path.open("a", encoding="utf-8") if args.ref_port else None
    try:
        while True:
            if args.duration and time.monotonic() - started >= args.duration:
                break
            # Short timeout so Ctrl+C works on Windows
            # Krótki timeout, żeby Ctrl+C działał na Windows
            for key, _ in selector.select(timeout=0.5):
                data, addr = key.fileobj.recvfrom(65535)
                now = time.monotonic()
                stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
                source = f"{addr[0]}:{addr[1]}"
                if key.data == "ref":
                    recorder.reference_messages += 1
                    try:
                        reference = json.loads(data.decode("utf-8"))
                    except UnicodeDecodeError, json.JSONDecodeError:
                        reference = {"_invalid_raw_hex": data.hex()}
                    ref_file.write(json.dumps({"t": stamp, "src": source, "ref": reference}) + "\n")
                    ref_file.flush()
                    if not args.quiet:
                        print(f"{stamp[11:23]} REF JSON from {source}, {len(data)} B")
                    continue
                raw_file.write(json.dumps({"t": stamp, "src": source, "hex": data.hex()}) + "\n")
                raw_file.flush()
                frames = recorder.add(data, now)
                if not args.quiet:
                    print(f"{stamp[11:23]} {source} {len(data)} B, {len(frames)} frame(s)")
                    for frame in frames:
                        print(f"    {frame.describe()}")
    except KeyboardInterrupt:
        pass
    finally:
        raw_file.close()
        if ref_file:
            ref_file.close()
        report = recorder.report()
        stats_path.write_text(report + "\n", encoding="utf-8")
        print()
        print(report)
        print(f"\nStatistics saved / statystyka zapisana: {stats_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
