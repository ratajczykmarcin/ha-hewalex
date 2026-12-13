"""Register store: latest values of all registers seen on the bus.

Magazyn rejestrów: najnowsze wartości wszystkich rejestrów widzianych na magistrali.

The integration only listens, so it takes every read response of the controller,
no matter who asked (ekontrol or another client). Data are kept per byte address,
so any request layout works (Hewalex already changed the request blocks once).
Integracja tylko słucha, więc bierze każdą odpowiedź sterownika na odczyt, niezależnie
od tego, kto pytał (ekontrol albo inny klient). Dane są trzymane per adres bajtu, więc
działa każdy układ zapytań (Hewalex raz już zmienił bloki zapytań).
"""

from __future__ import annotations

import time
from collections.abc import Iterable

from .frame import Frame, Function
from .registers import PCCO_REGISTERS, Register

# Default controller address on the bus (panel setting)
# Domyślny adres sterownika na magistrali (ustawienie panelu)
CONTROLLER_PHYS = 4
CONTROLLER_LOG = 2


class RegisterStore:
    """Latest register bytes and decoded values / najnowsze bajty i wartości rejestrów."""

    def __init__(
        self,
        registers: Iterable[Register] = PCCO_REGISTERS,
        *,
        controller_phys: int = CONTROLLER_PHYS,
        controller_log: int = CONTROLLER_LOG,
    ) -> None:
        self._registers = {reg.address: reg for reg in registers}
        self._controller = (controller_phys, controller_log)
        self._bytes: dict[int, int] = {}
        self._updated: dict[int, float] = {}
        # Register addresses sorted by address, for range lookups
        # Adresy rejestrów posortowane, do wyszukiwania po zakresie
        self._sorted = sorted(self._registers.values(), key=lambda reg: reg.address)
        self.frames_applied = 0

    @property
    def registers(self) -> dict[int, Register]:
        """Known registers by address / znane rejestry według adresu."""
        return self._registers

    def accepts(self, frame: Frame) -> bool:
        """True if the frame carries controller register data / ramka niesie dane sterownika."""
        return (
            frame.function == Function.READ_RESPONSE
            and not frame.is_error
            and frame.start is not None
            and (frame.src_phys, frame.src_log) == self._controller
        )

    def apply(self, frame: Frame, now: float | None = None) -> set[int]:
        """Store data of a controller read response; return addresses of changed registers.

        Zapisuje dane odpowiedzi sterownika; zwraca adresy rejestrów, których wartość się zmieniła.

        A register counts as changed when all its bytes are known and its raw value differs
        from before (also when it becomes known for the first time).
        Rejestr jest zmieniony, gdy znane są wszystkie jego bajty, a surowa wartość różni się
        od poprzedniej (także gdy staje się znany po raz pierwszy).
        """
        if not self.accepts(frame):
            return set()
        assert frame.start is not None  # checked in accepts() / sprawdzone w accepts()
        stamp = time.monotonic() if now is None else now
        start, end = frame.start, frame.start + len(frame.data)
        affected = [reg for reg in self._sorted if reg.address < end and reg.end > start]
        before = {reg.address: self.raw(reg.address) for reg in affected}
        for offset, byte in enumerate(frame.data):
            self._bytes[start + offset] = byte
            self._updated[start + offset] = stamp
        self.frames_applied += 1
        changed = set()
        for reg in affected:
            raw = self.raw(reg.address)
            if raw is not None and raw != before[reg.address]:
                changed.add(reg.address)
        return changed

    def raw(self, address: int) -> int | None:
        """Raw value, or None if not all bytes are known / surowa wartość albo None."""
        reg = self._registers[address]
        try:
            data = bytes(self._bytes[a] for a in range(reg.address, reg.end))
        except KeyError:
            return None
        return reg.raw_from(data)

    def value(self, address: int) -> int | float | None:
        """Scaled value, or None if unknown / wartość po przeskalowaniu albo None."""
        raw = self.raw(address)
        return None if raw is None else self._registers[address].value_from_raw(raw)

    def updated_at(self, address: int) -> float | None:
        """When the register was last fully refreshed / kiedy rejestr odświeżono w całości."""
        reg = self._registers[address]
        stamps = [self._updated.get(a) for a in range(reg.address, reg.end)]
        if any(stamp is None for stamp in stamps):
            return None
        return min(stamp for stamp in stamps if stamp is not None)

    def snapshot(self) -> dict[int, int]:
        """Copy of all known bytes by address / kopia wszystkich znanych bajtów według adresu."""
        return dict(self._bytes)

    def values(self) -> dict[int, int | float]:
        """All known scaled values by address / wszystkie znane wartości według adresu."""
        result = {}
        for address in self._registers:
            value = self.value(address)
            if value is not None:
                result[address] = value
        return result
