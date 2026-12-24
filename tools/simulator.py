#!/usr/bin/env python3
"""Simulated converter with a G-426 controller behind it, for testing polling without the pump.

Symulowany konwerter ze sterownikiem G-426 za nim, do testów odpytywania bez pompy.

It answers read requests from a register snapshot (taken from a capture), takes writes into it
(answering like the controller, optionally with "busy" errors) and can also play ekontrol's
traffic: register 76 every ``poll_period`` and the full read series every ``cycle_period``.
Like the real converter it forwards everything "on the bus" to one destination. A request that
arrives while the bus is busy counts as a collision and gets no answer.
Odpowiada na zapytania odczytu z kopii rejestrów (z nagrania), przyjmuje do niej zapisy
(odpowiadając jak sterownik, opcjonalnie błędem „zajęty”) i może odgrywać ruch ekontrol:
rejestr 76 co ``poll_period`` i pełną serię co ``cycle_period``. Jak prawdziwy konwerter
przesyła wszystko „z magistrali” do jednego odbiorcy. Zapytanie, które przyjdzie przy zajętej
magistrali, liczy się jako kolizja i zostaje bez odpowiedzi.

Usage / Użycie (it only talks to the given local addresses / mówi tylko z podanymi adresami):
    .venv/Scripts/python tools/simulator.py captures/FILE.jsonl --to 127.0.0.1:4196 --port 4199
    .venv/Scripts/python tools/simulator.py captures/FILE.jsonl --to 127.0.0.1:4196 --ekontrol
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"))

from geco import Frame, FrameParser, Function, RegisterStore, build_error_frame, build_frame
from geco.registers import PCCO_READ_BLOCKS
from replay import load_records

CONTROLLER = (4, 2)
EKONTROL = (1, 1)


def memory_from_capture(path: Path) -> dict[int, int]:
    """Register bytes seen in a capture / bajty rejestrów widziane w nagraniu."""
    store, parser = RegisterStore(), FrameParser()
    for stamp, data in load_records(path):
        for frame in parser.feed(data):
            store.apply(frame, stamp)
    return store.snapshot()


class ControllerSimulator(asyncio.DatagramProtocol):
    """See the module description / zob. opis modułu."""

    def __init__(
        self,
        memory: dict[int, int],
        destination: tuple[str, int],
        *,
        answer_delay: float = 0.025,
        answer_time: float = 0.021,
        drop_requests: int = 0,
        reject_writes: int = 0,
        ignore_writes: int = 0,
        apply_writes: bool = True,
        write_busy_time: float = 0.0,
    ) -> None:
        self.memory = memory
        self.destination = destination
        self.answer_delay = answer_delay
        # The bus is busy from the request until the answer has been sent (80 B take ~21 ms)
        # Magistrala jest zajęta od zapytania do końca odpowiedzi (80 B trwa ok. 21 ms)
        self.answer_time = answer_time
        self.drop_requests = drop_requests  # ignore the first N requests / pomiń N pierwszych
        # Writes: answer the first N with error 9 ("busy"), leave the first N unanswered, or
        # confirm without changing the value / zapisy: pierwszym N odpowiedz błędem 9
        # („zajęty”), pierwsze N zostaw bez odpowiedzi albo potwierdzaj bez zmiany wartości
        self.reject_writes = reject_writes
        self.ignore_writes = ignore_writes
        self.apply_writes = apply_writes
        # Like the controller: "busy" (error 9) to a write that comes this soon after the last
        # accepted one / jak sterownik: „zajęty” na zapis tak szybko po ostatnim przyjętym
        self.write_busy_time = write_busy_time
        self._last_accepted_write: float | None = None
        self.write_requests = 0
        self.writes: list[tuple[int, bytes, tuple[int, int]]] = []  # (start, data, from)
        self.requests = 0
        self.answered = 0
        self.collisions = 0
        # (time, who came, who held the bus) / (czas, kto przyszedł, kto zajmował magistralę)
        self.collision_log: list[tuple[float, str, str]] = []
        self._busy_owner = ""
        # Requests that came too soon after ekontrol's answer: on the real bus ekontrol then
        # repeats its poll (measured 2026-12-13) / zapytania zbyt szybko po odpowiedzi dla
        # ekontrol: na prawdziwej magistrali ekontrol wtedy powtarza odczyt
        self.ekontrol_repeats = 0
        self.ekontrol_quiet_after = 0.35
        self._last_ekontrol_answer: float | None = None
        self._parser = FrameParser()
        self._busy_until = 0.0
        self._transport: asyncio.DatagramTransport | None = None
        self._ekontrol: asyncio.Task[None] | None = None
        self.port = 0  # converter port after start() / port konwertera po start()

    # --- network / sieć ---
    async def start(self, host: str = "127.0.0.1", port: int = 0) -> int:
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(lambda: self, local_addr=(host, port))
        self._transport = transport
        self.port = transport.get_extra_info("sockname")[1]
        return self.port

    async def stop(self) -> None:
        if self._ekontrol is not None:
            self._ekontrol.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ekontrol
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    def _forward(self, frame: bytes) -> None:
        if self._transport is not None:
            self._transport.sendto(frame, self.destination)

    # --- bus / magistrala ---
    def _occupy(self, who: str = "") -> bool:
        """Start a transaction; False if the bus is busy (collision) / zajęcie magistrali."""
        now = asyncio.get_running_loop().time()
        if now < self._busy_until:
            self.collisions += 1
            self.collision_log.append((now, who, self._busy_owner))
            return False
        self._busy_owner = who
        self._busy_until = now + self.answer_delay + self.answer_time
        return True

    def _answer(self, src: tuple[int, int], start: int, count: int) -> bytes:
        data = bytes(self.memory.get(address, 0) for address in range(start, start + count))
        return build_frame(
            dst_phys=src[0], src_phys=CONTROLLER[0], dst_log=src[1], src_log=CONTROLLER[1],
            function=Function.READ_RESPONSE, start=start, count=count, data=data,
        )  # fmt: skip

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        """A request from the integration goes onto the bus / zapytanie integracji na magistralę."""
        for frame in self._parser.feed(data):
            if frame.start is None:
                continue
            if frame.function == Function.WRITE_REQUEST:
                self._write_received(frame)
                continue
            if frame.function != Function.READ_REQUEST:
                continue
            self.requests += 1
            if self.drop_requests > 0:
                self.drop_requests -= 1
                continue
            self._check_ekontrol_quiet()
            if not self._occupy(f"integration {frame.start}"):
                continue  # garbled by a collision / zniekształcone przez kolizję
            answer = self._answer((frame.src_phys, frame.src_log), frame.start, frame.count or 0)
            asyncio.get_running_loop().call_later(self.answer_delay, self._send_answer, answer)

    def _check_ekontrol_quiet(self) -> None:
        now = asyncio.get_running_loop().time()
        if (
            self._last_ekontrol_answer is not None
            and now - self._last_ekontrol_answer < self.ekontrol_quiet_after
        ):
            self.ekontrol_repeats += 1

    def _write_received(self, frame: Frame) -> None:
        """A write from the integration, answered like the controller does / zapis integracji."""
        assert frame.start is not None
        self.write_requests += 1
        if self.ignore_writes > 0:
            self.ignore_writes -= 1
            return
        self._check_ekontrol_quiet()
        if not self._occupy(f"integration write {frame.start}"):
            return
        src = (frame.src_phys, frame.src_log)
        now = asyncio.get_running_loop().time()
        busy = (
            self._last_accepted_write is not None
            and now - self._last_accepted_write < self.write_busy_time
        )
        if self.reject_writes > 0 or busy:
            if not busy:
                self.reject_writes -= 1
            answer = build_error_frame(
                dst_phys=src[0], src_phys=CONTROLLER[0], dst_log=src[1], src_log=CONTROLLER[1],
                function=Function.WRITE_RESPONSE, code=9,
            )  # fmt: skip
        else:
            self.writes.append((frame.start, frame.data, src))
            self._last_accepted_write = now
            if self.apply_writes:
                for offset, byte in enumerate(frame.data):
                    self.memory[frame.start + offset] = byte
            answer = build_frame(
                dst_phys=src[0], src_phys=CONTROLLER[0], dst_log=src[1], src_log=CONTROLLER[1],
                function=Function.WRITE_RESPONSE, start=frame.start, count=frame.count or 0,
            )  # fmt: skip
        asyncio.get_running_loop().call_later(self.answer_delay, self._forward, answer)

    def _send_answer(self, answer: bytes) -> None:
        self.answered += 1
        self._forward(answer)

    # --- ekontrol / ekontrol ---
    def start_ekontrol(
        self,
        *,
        poll_period: float = 3.1,
        cycle_period: float = 56.6,
        series_spacing: float = 0.3,
        first_series_after: float | None = None,
        write_period: float | None = None,
        quiet_after: float = 0.35,
    ) -> None:
        """Play ekontrol's traffic in the background / odgrywanie ruchu ekontrol w tle."""
        self.ekontrol_quiet_after = quiet_after
        self._ekontrol = asyncio.get_running_loop().create_task(
            self._run_ekontrol(
                poll_period, cycle_period, series_spacing, first_series_after, write_period
            )
        )

    async def _ekontrol_read(self, start: int, count: int) -> None:
        if not self._occupy(f"ekontrol {start}"):
            return  # ekontrol would retry later / ekontrol ponowiłby później
        request = build_frame(
            dst_phys=CONTROLLER[0], src_phys=EKONTROL[0], dst_log=CONTROLLER[1],
            src_log=EKONTROL[1], function=Function.READ_REQUEST, start=start, count=count,
        )  # fmt: skip
        self._forward(request)
        await asyncio.sleep(self.answer_delay)
        self._forward(self._answer(EKONTROL, start, count))
        self._last_ekontrol_answer = asyncio.get_running_loop().time()

    async def _ekontrol_write(self) -> None:
        """ekontrol writes its network state into registers 50-75 / ekontrol zapisuje rej. 50-75."""
        if not self._occupy("ekontrol write 50"):
            return
        self._forward(
            build_frame(
                dst_phys=CONTROLLER[0], src_phys=EKONTROL[0], dst_log=CONTROLLER[1],
                src_log=EKONTROL[1], function=Function.WRITE_REQUEST, start=50, count=26,
                data=bytes(26),
            )
        )  # fmt: skip
        await asyncio.sleep(self.answer_delay)
        self._forward(
            build_frame(
                dst_phys=EKONTROL[0], src_phys=CONTROLLER[0], dst_log=EKONTROL[1],
                src_log=CONTROLLER[1], function=Function.WRITE_RESPONSE, start=50, count=26,
            )
        )  # fmt: skip
        self._last_ekontrol_answer = asyncio.get_running_loop().time()

    async def _run_ekontrol(
        self,
        poll_period: float,
        cycle_period: float,
        series_spacing: float,
        first_series_after: float | None,
        write_period: float | None,
    ) -> None:
        loop = asyncio.get_running_loop()
        started = loop.time()
        next_poll = started
        next_series = started + (cycle_period if first_series_after is None else first_series_after)
        next_write = started + write_period / 2 if write_period else float("inf")
        while True:
            now = loop.time()
            if now >= next_write:
                next_write += write_period  # type: ignore[operator]
                await self._ekontrol_write()
                continue
            if now >= next_series:
                next_series += cycle_period
                for start, count in PCCO_READ_BLOCKS:
                    await self._ekontrol_read(start, count)
                    await asyncio.sleep(series_spacing)
                # Skip register 76 polls missed during the series, keep the rhythm
                # Pomijamy odczyty rejestru 76 przypadające na serię, zachowując rytm
                while next_poll <= loop.time():
                    next_poll += poll_period
                continue
            if now >= next_poll:
                next_poll += poll_period
                await self._ekontrol_read(76, 2)
                continue
            await asyncio.sleep(max(0.0, min(next_poll, next_series, next_write) - now))


def _address(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":")
    return host, int(port)


async def _main(args: argparse.Namespace) -> None:
    simulator = ControllerSimulator(memory_from_capture(Path(args.capture)), _address(args.to))
    port = await simulator.start(args.bind, args.port)
    print(f"Simulated converter on {args.bind}:{port}, forwarding to {args.to}")
    if args.ekontrol:
        simulator.start_ekontrol(write_period=61.7)
        print("Playing ekontrol traffic / odgrywanie ruchu ekontrol")
    try:
        while True:
            await asyncio.sleep(10)
            print(
                f"requests {simulator.requests}, answered {simulator.answered}, "
                f"collisions {simulator.collisions}, too soon after ekontrol "
                f"{simulator.ekontrol_repeats}"
            )
    finally:
        await simulator.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulated converter and controller")
    parser.add_argument("capture", help="capture .jsonl with register values / nagranie")
    parser.add_argument("--to", required=True, help="where bus traffic goes, host:port")
    parser.add_argument("--bind", default="127.0.0.1", help="local address / adres lokalny")
    parser.add_argument("--port", type=int, default=4199, help="converter port / port konwertera")
    parser.add_argument("--ekontrol", action="store_true", help="play ekontrol traffic")
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(_main(parser.parse_args()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
