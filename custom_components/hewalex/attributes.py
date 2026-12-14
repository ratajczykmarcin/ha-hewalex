"""Entity attributes describing the register behind the entity.

Atrybuty encji opisujące rejestr stojący za encją.

The keys follow the parameter objects of the old setup, only the fields with content (user's
decision 2026-12-14): value (after scaling, as the state), raw_value (as read from the
register, added by the user), adr, name, action, b, multiplier, unit; min, max and step for
settings; form_array for registers with named values; array_bits_text for bit fields. Left out
are the portal form internals (form, color, name_chart, adradd, typeOfAdr, multi, format,
fixed, valueBy, dt). The data comes from the integration's corrected register list.
Klucze jak w obiektach parametrów dawnej konfiguracji, tylko pola z treścią (decyzja
użytkownika 2026-12-14): value (po przeliczeniu, jak stan), raw_value (tak, jak odczytana
z rejestru, dodana przez użytkownika), adr, name, action, b, multiplier, unit; min, max i step
dla nastaw; form_array dla rejestrów z nazwanymi wartościami; array_bits_text dla pól
bitowych. Pominięte są wewnętrzne pola formularzy portalu (form, color, name_chart, adradd,
typeOfAdr, multi, format, fixed, valueBy, dt). Dane pochodzą z poprawionej listy rejestrów
integracji.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .geco.limits import LIMITS
from .geco.registers import Register

# Fixed per register, so not stored in the history with every state change
# Stałe dla rejestru, więc nie zapisywane w historii przy każdej zmianie stanu
STATIC_ATTRIBUTES = frozenset(
    {"adr", "name", "action", "b", "multiplier", "unit", "min", "max", "step", "form_array",
     "array_bits_text", "bit"}
)  # fmt: skip


def multiplier(scale: float) -> int | float:
    """Node-RED's multiplier: value = raw / multiplier / mnożnik z Node-RED."""
    factor = 1 / scale
    return round(factor) if abs(factor - round(factor)) < 1e-9 else factor


def _options(options: dict[int, str]) -> list[str] | dict[str, str]:
    """A list like Node-RED's when the values are 0, 1, 2...; otherwise value -> text.

    Lista jak w Node-RED, gdy wartości to 0, 1, 2...; w innym razie wartość -> tekst.
    """
    if list(options) == list(range(len(options))):
        return list(options.values())
    return {str(raw): text for raw, text in options.items()}


def register_attributes(register: Register, raw: int | None) -> dict[str, Any]:
    """Attributes of one register from its raw value / atrybuty rejestru z surowej wartości.

    ``value`` is after scaling (as the state), ``raw_value`` as read from the register.
    ``value`` jest po przeliczeniu (jak stan), ``raw_value`` tak, jak odczytana z rejestru.
    """
    attributes: dict[str, Any] = {
        "value": None if raw is None else register.value_from_raw(raw),
        "raw_value": raw,
        "adr": register.address,
        "name": register.name,
        "action": "r/w" if register.writable else "r",
        "b": register.size,
        "multiplier": multiplier(register.scale),
        "unit": register.unit or "",
    }
    if register.writable and (limits := LIMITS.get(register.address)) is not None:
        minimum, maximum, step = limits
        attributes["min"] = minimum
        attributes["max"] = maximum
        if step is not None:
            attributes["step"] = step
    if register.options:
        attributes["form_array"] = _options(register.options)
    if register.bits:
        attributes["array_bits_text"] = list(register.bits)
    return attributes


def registers_attributes(
    registers: Sequence[Register], raws: Sequence[int | None]
) -> dict[str, Any]:
    """Attributes of an entity built from several registers (lists in register order).

    Atrybuty encji z kilku rejestrów (listy w kolejności rejestrów).
    """
    if len(registers) == 1:
        return register_attributes(registers[0], raws[0])
    attributes: dict[str, Any] = {
        "value": [
            None if raw is None else register.value_from_raw(raw)
            for register, raw in zip(registers, raws, strict=True)
        ],
        "raw_value": list(raws),
        "adr": [register.address for register in registers],
        "name": [register.name for register in registers],
    }
    # Shared fields once, different ones as lists / wspólne pola raz, różne jako listy
    for key, field in (
        ("action", lambda r: "r/w" if r.writable else "r"),
        ("b", lambda r: r.size),
        ("multiplier", lambda r: multiplier(r.scale)),
        ("unit", lambda r: r.unit or ""),
    ):
        found = [field(register) for register in registers]
        attributes[key] = found[0] if len(set(found)) == 1 else found
    return attributes
