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

Requires only the Python standard library.
Wymaga tylko biblioteki standardowej Pythona.

Usage / Użycie:
    .venv/Scripts/python tools/capture.py                  # port 4196, folder captures/
    .venv/Scripts/python tools/capture.py --duration 900   # stop after 15 min / koniec po 15 min
    .venv/Scripts/python tools/capture.py --ref-port 4197  # + reference JSON / + JSON wzorcowy
"""

from __future__ import annotations

import argparse
import itertools
import json
import selectors
import socket
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

FRAME_START = 0x69
HEADER_LEN = 8
# 10 B payload header + 2 B CRC16 / 10 B nagłówka payloadu + 2 B CRC16
PAYLOAD_MIN_LEN = 12

FUNCTIONS = {0x40: "READ_REQ", 0x50: "READ_RSP", 0x60: "WRITE_REQ", 0x70: "WRITE_RSP"}


def crc8_dvb_s2(data: bytes) -> int:
    """CRC-8/DVB-S2 (poly 0xD5, init 0x00): header checksum / suma kontrolna nagłówka."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0xD5) if crc & 0x80 else (crc << 1)
            crc &= 0xFF
    return crc


def crc16_xmodem(data: bytes) -> int:
    """CRC-16/XMODEM (poly 0x1021, init 0x0000): payload checksum / suma kontrolna payloadu."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def describe_frame(frame: bytes) -> dict:
    """Decode the addressing part of one valid frame.

    Dekoduje część adresową jednej poprawnej ramki.
    """
    payload = frame[HEADER_LEN:]
    crc_received = int.from_bytes(payload[-2:], "big")
    return {
        "dst_phys": frame[1],
        "src_phys": frame[2],
        "dst_log": payload[0] | payload[1] << 8,
        "src_log": payload[2] | payload[3] << 8,
        "func": payload[4],
        # Raw bytes 5..7 kept for protocol research / surowe bajty 5..7 do badania protokołu
        "flags": payload[5:8].hex(),
        "count": payload[7],
        "start": payload[8] | payload[9] << 8,
        "data_len": len(payload) - PAYLOAD_MIN_LEN,
        "crc16_ok": crc16_xmodem(payload[:-2]) == crc_received,
        "len": len(frame),
    }


def split_frames(buf: bytes) -> tuple[list[dict], int]:
    """Find all GECO frames in one datagram.

    Znajduje wszystkie ramki GECO w jednym datagramie.

    The converter sometimes glues a request and its response into one datagram.
    Konwerter czasem skleja zapytanie i odpowiedź w jeden datagram.

    Returns (frames, number of bytes that are not part of any valid frame).
    Zwraca (ramki, liczba bajtów nienależących do żadnej poprawnej ramki).
    """
    frames: list[dict] = []
    junk = 0
    i = 0
    size = len(buf)
    while i < size:
        # Look for the start byte / szukamy bajtu startu
        if buf[i] != FRAME_START or size - i < HEADER_LEN:
            i += 1
            junk += 1
            continue
        header = buf[i : i + HEADER_LEN]
        # Header CRC must match, otherwise 0x69 was just data
        # CRC nagłówka musi się zgadzać, w przeciwnym razie 0x69 było zwykłym bajtem danych
        if crc8_dvb_s2(header[:7]) != header[7]:
            i += 1
            junk += 1
            continue
        total = HEADER_LEN + header[6]
        if header[6] < PAYLOAD_MIN_LEN or size - i < total:
            # Truncated or malformed frame / ramka ucięta lub błędna
            i += 1
            junk += 1
            continue
        frames.append(describe_frame(buf[i : i + total]))
        i += total
    return frames, junk


def format_frame(frame: dict) -> str:
    """One-line human readable frame description / jednoliniowy opis ramki."""
    name = FUNCTIONS.get(frame["func"], f"0x{frame['func']:02X}")
    return (
        f"{frame['src_phys']}/{frame['src_log']} -> {frame['dst_phys']}/{frame['dst_log']} "
        f"{name:<9} start={frame['start']:<5} count={frame['count']:<3} "
        f"data={frame['data_len']:<3}B len={frame['len']:<3} "
        f"crc16={'ok' if frame['crc16_ok'] else 'ERR'} [{frame['flags']}]"
    )


class Stats:
    """Collects statistics per frame type / zbiera statystyki dla każdego typu ramki."""

    def __init__(self) -> None:
        self.datagrams = 0
        self.frames = 0
        self.multi_frame_datagrams = 0
        self.junk_bytes = 0
        self.crc16_errors = 0
        self.reference_messages = 0
        self.times: dict[tuple, list[float]] = defaultdict(list)
        self.errors: dict[tuple, int] = defaultdict(int)

    def add(self, now: float, frames: list[dict], junk: int) -> None:
        self.datagrams += 1
        self.junk_bytes += junk
        if len(frames) > 1:
            self.multi_frame_datagrams += 1
        for frame in frames:
            self.frames += 1
            key = (
                f"{frame['src_phys']}/{frame['src_log']}",
                f"{frame['dst_phys']}/{frame['dst_log']}",
                FUNCTIONS.get(frame["func"], f"0x{frame['func']:02X}"),
                frame["start"],
                frame["count"],
            )
            self.times[key].append(now)
            if not frame["crc16_ok"]:
                self.crc16_errors += 1
                self.errors[key] += 1

    def report(self, elapsed: float) -> str:
        lines = [
            f"Capture time / czas nagrania: {elapsed:.0f} s",
            f"Datagrams / datagramy: {self.datagrams}",
            f"Frames / ramki: {self.frames}",
            f"Multi-frame datagrams / datagramy z wieloma ramkami: {self.multi_frame_datagrams}",
            f"Junk bytes / bajty poza ramkami: {self.junk_bytes}",
            f"CRC16 errors / błędy CRC16: {self.crc16_errors}",
            f"Reference JSON messages / komunikaty JSON referencyjne: {self.reference_messages}",
            "",
            f"{'src':>5} {'dst':>5} {'func':<9} {'start':>5} {'count':>5} {'n':>5} "
            f"{'avg_s':>7} {'min_s':>7} {'max_s':>7} {'crc_err':>7}",
        ]
        for key in sorted(self.times, key=lambda k: (k[2], k[3], k[0])):
            stamps = self.times[key]
            gaps = [b - a for a, b in itertools.pairwise(stamps)]
            avg = f"{sum(gaps) / len(gaps):7.1f}" if gaps else f"{'-':>7}"
            low = f"{min(gaps):7.1f}" if gaps else f"{'-':>7}"
            high = f"{max(gaps):7.1f}" if gaps else f"{'-':>7}"
            src, dst, func, start, count = key
            lines.append(
                f"{src:>5} {dst:>5} {func:<9} {start:>5} {count:>5} {len(stamps):>5} "
                f"{avg} {low} {high} {self.errors.get(key, 0):>7}"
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

    stats = Stats()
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
                    stats.reference_messages += 1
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
                frames, junk = split_frames(data)
                stats.add(now, frames, junk)
                if not args.quiet:
                    note = f" (+{junk} junk B)" if junk else ""
                    print(f"{stamp[11:23]} {source} {len(data)} B, {len(frames)} frame(s){note}")
                    for frame in frames:
                        print(f"    {format_frame(frame)}")
    except KeyboardInterrupt:
        pass
    finally:
        raw_file.close()
        if ref_file:
            ref_file.close()
        report = stats.report(time.monotonic() - started)
        stats_path.write_text(report + "\n", encoding="utf-8")
        print()
        print(report)
        print(f"\nStatistics saved / statystyka zapisana: {stats_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
