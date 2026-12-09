"""Tests of RegisterStore, including a replay of a real (anonymized) capture.

Testy RegisterStore, w tym odtworzenie prawdziwego (zanonimizowanego) nagrania.

Fixture: 4 minutes of bus traffic (2026-12-09 21:43:30-21:47:30) during which the user changed
the DHW eco temperature 46 -> 42 C, plus the values Node-RED published at the same time.
Dane: 4 minuty ruchu (2026-12-09 21:43:30-21:47:30), w trakcie których użytkownik zmienił
temperaturę CWU eko 46 -> 42 °C, oraz wartości opublikowane w tym czasie przez Node-RED.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from geco import FrameParser, RegisterStore, build_frame, decode_frame
from geco.registers import PCCO_REGISTERS

FIXTURE = Path(__file__).parent / "fixtures" / "capture_20261209_cwu_change"

RSP_76 = bytes.fromhex("6901048400000ee501000200508000024c000000d84f")
REQ_76 = bytes.fromhex("6904018400000c0c02000100408000024c00f758")
RSP_300 = bytes.fromhex(
    "69010484000048f9010002005080003c2c01fbffd9ff5302d7ff01000100010001009a015200dc003d"
    "00010039000100cb000000500000000000000000000000000000000000000000000000000083e8"
)
WRITE_ERROR = bytes.fromhex("6901048400000a1b0100020070c000093938")

# Registers Node-RED decodes wrongly: (address, correct value, Node-RED value)
# Rejestry błędnie dekodowane przez Node-RED: (adres, poprawna wartość, wartość Node-RED)
NODE_RED_BUGS = [
    (1022, 5.0, 50),
    (1026, 2.0, 20),
    (1048, 9.0, 90),
    (1060, 3.0, 30),
    (1082, 20, 5120),
    (1286, 5, 0.5),
]
# Settings and identity values that must match Node-RED exactly
# Ustawienia i dane identyfikacyjne, które muszą się zgadzać z Node-RED dokładnie
STABLE = [100, 106, 110, 128, 1002, 1012, 1070, 1072, 1162, 1192, 1234, 1236, 1258, 1262]


def _response(start: int, data: bytes) -> bytes:
    return build_frame(
        dst_phys=1, src_phys=4, dst_log=1, src_log=2, function=0x50,
        start=start, count=len(data), data=data,
    )  # fmt: skip


def test_store_single_frame() -> None:
    store = RegisterStore()
    changed = store.apply(decode_frame(RSP_300), now=1.0)
    assert 300 in changed
    assert store.raw(300) == -5
    assert store.value(300) == -0.5
    assert store.value(130) is None  # block 100 not seen yet / blok 100 jeszcze nie widziany
    assert store.updated_at(300) == 1.0
    assert store.frames_applied == 1


def test_store_ignores_other_frames() -> None:
    store = RegisterStore()
    assert store.apply(decode_frame(REQ_76)) == set()  # request / zapytanie
    assert store.apply(decode_frame(WRITE_ERROR)) == set()  # error / błąd
    foreign = build_frame(
        dst_phys=1, src_phys=5, dst_log=1, src_log=2, function=0x50, start=76, count=2,
        data=b"\x01\x00",
    )  # fmt: skip
    assert store.apply(decode_frame(foreign)) == set()  # not the controller / nie sterownik
    assert store.frames_applied == 0


def test_store_reports_only_changes() -> None:
    store = RegisterStore()
    assert store.apply(decode_frame(RSP_76)) == {76}  # first time known / pierwszy raz znany
    assert store.apply(decode_frame(RSP_76)) == set()
    assert store.apply(decode_frame(_response(76, b"\x01\x00"))) == {76}
    assert store.value(76) == 1


def test_store_register_split_between_frames() -> None:
    store = RegisterStore()
    # 1246 is a 4-byte schedule; the first frame brings only its first 2 bytes
    # 1246 to 4-bajtowy harmonogram; pierwsza ramka przynosi tylko 2 pierwsze bajty
    store.apply(decode_frame(_response(1244, bytes.fromhex("0000feff"))))
    assert store.raw(1246) is None
    changed = store.apply(decode_frame(_response(1248, bytes.fromhex("ff00"))))
    assert 1246 in changed
    assert store.raw(1246) == 0x00FFFFFE


def _replay() -> list[tuple[float, str, object]]:
    events: list[tuple[float, str, object]] = []
    with FIXTURE.with_suffix(".jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            stamp = datetime.fromisoformat(record["t"]).timestamp()
            events.append((stamp, "raw", bytes.fromhex(record["hex"])))
    with Path(str(FIXTURE) + "-ref.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            stamp = datetime.fromisoformat(record["t"]).timestamp()
            events.append((stamp, "ref", record["ref"]))
    events.sort(key=lambda event: event[0])
    return events


@pytest.fixture(scope="module")
def replay_result() -> dict:
    """Replay the fixture once / jednorazowe odtworzenie danych testowych."""
    store = RegisterStore()
    parser = FrameParser()
    refs: list[tuple[dict, dict]] = []
    changes_1072: list[int | float | None] = []
    for stamp, kind, payload in _replay():
        if kind == "raw":
            for frame in parser.feed(payload):
                if 1072 in store.apply(frame, now=stamp):
                    changes_1072.append(store.value(1072))
        elif len(store.values()) == len(PCCO_REGISTERS):
            # Compare only after one full ekontrol cycle was seen
            # Porównujemy dopiero po zobaczeniu pełnego cyklu ekontrol
            refs.append((payload, dict(store.values())))
    return {"store": store, "parser": parser, "refs": refs, "changes_1072": changes_1072}


def test_fixture_parses_cleanly(replay_result: dict) -> None:
    parser = replay_result["parser"]
    assert parser.crc_errors == 0
    assert parser.frames > 400


def test_fixture_all_registers_known(replay_result: dict) -> None:
    store = replay_result["store"]
    assert len(store.values()) == len(PCCO_REGISTERS)


def test_fixture_matches_node_red(replay_result: dict) -> None:
    assert len(replay_result["refs"]) >= 10
    for ref, ours in replay_result["refs"]:
        for address in STABLE:
            assert ours[address] == pytest.approx(float(ref[f"p{address}"])), address


def test_fixture_fixes_node_red_bugs(replay_result: dict) -> None:
    for ref, ours in replay_result["refs"]:
        for address, correct, node_red in NODE_RED_BUGS:
            assert ours[address] == pytest.approx(correct), address
            assert float(ref[f"p{address}"]) == pytest.approx(node_red), address


def test_fixture_dhw_eco_change(replay_result: dict) -> None:
    # The user lowered the DHW eco temperature during the capture
    # Użytkownik obniżył temperaturę CWU eko w trakcie nagrania
    assert replay_result["changes_1072"] == [46.0, 42.0]
    assert replay_result["store"].value(106) == 1234567  # anonymized / zanonimizowany
