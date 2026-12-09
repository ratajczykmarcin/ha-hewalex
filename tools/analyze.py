#!/usr/bin/env python3
"""Summarize a capture file written by tools/capture.py (works while it is still recording).

Podsumowanie pliku nagrania z tools/capture.py (działa także w trakcie nagrywania).

Usage / Użycie:
    .venv/Scripts/python tools/analyze.py                  # newest capture / najnowsze nagranie
    .venv/Scripts/python tools/analyze.py FILE.jsonl       # given file / wskazany plik
    .venv/Scripts/python tools/analyze.py --last 20        # + last 20 datagrams / + 20 ostatnich
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from capture import Stats, format_frame, split_frames


def newest_capture(folder: Path) -> Path | None:
    """Newest raw capture file (not -ref) / najnowszy plik surowego nagrania (nie -ref)."""
    files = [p for p in folder.glob("capture-*.jsonl") if not p.name.endswith("-ref.jsonl")]
    return max(files, key=lambda p: p.name) if files else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture summary / podsumowanie nagrania")
    parser.add_argument("file", nargs="?", help="capture .jsonl / plik nagrania")
    parser.add_argument(
        "--last", type=int, default=0, help="show last N datagrams / pokaż N ostatnich"
    )
    args = parser.parse_args()

    path = Path(args.file) if args.file else newest_capture(Path("captures"))
    if path is None or not path.exists():
        print("No capture file / brak pliku nagrania")
        return 1

    stats = Stats()
    records = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                records.append(json.loads(line))
    if not records:
        print(f"{path}: empty / pusty")
        return 0

    for record in records:
        stamp = datetime.fromisoformat(record["t"]).timestamp()
        frames, junk = split_frames(bytes.fromhex(record["hex"]))
        stats.add(stamp, frames, junk)

    ref_path = path.with_name(path.stem + "-ref.jsonl")
    if ref_path.exists():
        with ref_path.open(encoding="utf-8") as handle:
            stats.reference_messages = sum(1 for line in handle if line.strip())

    first = datetime.fromisoformat(records[0]["t"])
    last = datetime.fromisoformat(records[-1]["t"])
    print(f"File / plik: {path}")
    print(f"From / od {first:%H:%M:%S} to / do {last:%H:%M:%S}")
    print(stats.report((last - first).total_seconds()))

    if args.last:
        print(f"\nLast {args.last} datagrams / ostatnie {args.last} datagramów:")
        for record in records[-args.last :]:
            frames, junk = split_frames(bytes.fromhex(record["hex"]))
            note = f" (+{junk} junk B)" if junk else ""
            print(f"{record['t'][11:23]} {record['src']}{note}")
            for frame in frames:
                print(f"    {format_frame(frame)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
