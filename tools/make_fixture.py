#!/usr/bin/env python3
"""Cut an anonymized time window from a capture, for use as a test fixture.

Wycina zanonimizowany fragment nagrania do użycia jako dane testowe.

Replaced before saving (CRC16 recalculated) / podmieniane przed zapisem (z przeliczeniem CRC16):
    - pump serial number, registers 106-109 / numer seryjny pompy, rejestry 106-109
    - ekontrol IP address, written to registers 62-65 / adres IP ekontrol w rejestrach 62-65
    - p106 in the reference JSON / p106 w JSON wzorcowym

Usage / Użycie:
    .venv/Scripts/python tools/make_fixture.py CAPTURE.jsonl 21:43:30 21:47:30 tests/fixtures/NAME
    -> NAME.jsonl and NAME-ref.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import Frame, Function, build_frame, parse_frames

FAKE_SERIAL = 1234567
FAKE_IP = bytes([192, 168, 1, 100])
SERIAL_ADDR = 106
IP_ADDR = 62


def _replace(data: bytearray, start: int, address: int, new: bytes) -> bool:
    """Overwrite bytes of a register range if the frame covers them / nadpisuje bajty rejestru."""
    offset = address - start
    if offset >= 0 and offset + len(new) <= len(data):
        data[offset : offset + len(new)] = new
        return True
    return False


def anonymize_frame(frame: Frame) -> bytes:
    """Return frame bytes with private data replaced / zwraca bajty ramki bez danych prywatnych."""
    if frame.start is None or not frame.data:
        return frame.raw
    data = bytearray(frame.data)
    changed = False
    if frame.function == Function.READ_RESPONSE:
        changed = _replace(data, frame.start, SERIAL_ADDR, FAKE_SERIAL.to_bytes(4, "little"))
    elif frame.function == Function.WRITE_REQUEST:
        changed = _replace(data, frame.start, IP_ADDR, FAKE_IP)
    if not changed:
        return frame.raw
    return build_frame(
        dst_phys=frame.dst_phys,
        src_phys=frame.src_phys,
        dst_log=frame.dst_log,
        src_log=frame.src_log,
        function=frame.function,
        start=frame.start,
        count=frame.count,
        data=bytes(data),
        status=frame.status,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Make anonymized fixture / utwórz dane testowe")
    parser.add_argument("capture", help="capture .jsonl / plik nagrania")
    parser.add_argument("start", help="HH:MM:SS")
    parser.add_argument("end", help="HH:MM:SS")
    parser.add_argument("out", help="output path without extension / ścieżka bez rozszerzenia")
    args = parser.parse_args()

    capture = Path(args.capture)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def in_window(stamp: str) -> bool:
        return args.start <= stamp[11:19] <= args.end

    count = 0
    with (
        capture.open(encoding="utf-8") as src,
        out.with_suffix(".jsonl").open("w", encoding="utf-8", newline="\n") as dst,
    ):
        for line in src:
            record = json.loads(line)
            if not in_window(record["t"]):
                continue
            datagram = bytes.fromhex(record["hex"])
            frames, _ = parse_frames(datagram)
            for frame in frames:
                datagram = datagram.replace(frame.raw, anonymize_frame(frame))
            record["hex"] = datagram.hex()
            record["src"] = "converter"
            dst.write(json.dumps(record) + "\n")
            count += 1

    ref_count = 0
    ref_src = capture.with_name(capture.stem + "-ref.jsonl")
    if ref_src.exists():
        with (
            ref_src.open(encoding="utf-8") as src,
            Path(str(out) + "-ref.jsonl").open("w", encoding="utf-8", newline="\n") as dst,
        ):
            for line in src:
                record = json.loads(line)
                if not in_window(record["t"]):
                    continue
                if "p106" in record["ref"]:
                    record["ref"]["p106"] = FAKE_SERIAL
                record["src"] = "node-red"
                dst.write(json.dumps(record, ensure_ascii=False) + "\n")
                ref_count += 1

    print(f"datagrams / datagramy: {count}, reference / wzorcowe: {ref_count} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
