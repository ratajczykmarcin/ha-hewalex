"""Entity catalog: how every controller register appears in Home Assistant, with EN and PL names.

Katalog encji: jak każdy rejestr sterownika wygląda w Home Assistant, z nazwami EN i PL.

This module is the single source of entity names. ``tools/gen_translations.py`` writes the
``entity`` section of ``translations/en.json`` and ``pl.json`` from it; a test checks they match.
It has no imports from Home Assistant or the rest of the package, so tools can load it directly.
Ten moduł to jedyne źródło nazw encji. ``tools/gen_translations.py`` zapisuje z niego sekcję
``entity`` w ``translations/en.json`` i ``pl.json``; test sprawdza zgodność. Nie importuje niczego
z Home Assistant ani z reszty pakietu, więc narzędzia mogą go wczytać bezpośrednio.

Translation keys are based on addresses (``p130``, bits ``p208_3``), so they never change.
Enum states use readable English keys, because they show up in automations.
Klucze tłumaczeń bazują na adresach (``p130``, bity ``p208_3``), więc się nie zmieniają.
Stany enumów mają czytelne klucze angielskie, bo widać je w automatyzacjach.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final

SENSOR: Final = "sensor"  # number or enum sensor / sensor liczbowy albo enum
BINARY: Final = "binary"  # on when the raw value > 0 / włączony, gdy surowa wartość > 0
HIDDEN: Final = "hidden"  # shown by another entity / pokazywany przez inną encję

# Settings that can be written when writing is on (user 2026-12-24). The registers are the same
# as geco.limits.WRITABLE (a test checks it; this module imports nothing). With writing on,
# each one is a single entity: a number or a switch instead of its sensor.
# Nastawy do zapisu przy włączonym zapisie (użytkownik 2026-12-24). Rejestry są te same co
# geco.limits.WRITABLE (sprawdza to test; ten moduł niczego nie importuje). Przy włączonym
# zapisie każda jest jedną encją: number albo przełącznikiem zamiast swojego sensora.
NUMBER_SETTINGS: Final = (
    1070, 1072, 1012, 1258, 1262, 1176, 1178, 1192, 1222, 1234, 1236, 1022, 1378, 1414,
)  # fmt: skip
# Register switches (on = 1, off = 0); names of the sensor unless given
# Przełączniki rejestrów (włączony = 1, wyłączony = 0); nazwy sensora, chyba że podane
SWITCH_SETTINGS: Final[dict[int, tuple[str, str] | None]] = {
    1000: ("Heat pump enabled", "Włączenie pompy ciepła"),  # as in the portal / jak w portalu
    1160: None,
    1172: None,  # circuit 1 on / obieg CO1 włączony
    1370: None,  # hot water heater / grzałka CWU
    1410: None,  # heating heater / grzałka CO
    1372: ("Guest mode, hot water", "Tryb gościa CWU"),  # the controller ends it / kończy sterownik
}
# Hourly program switched on for all hours of every day, or off (user 2026-12-24, variant B)
# Program godzinowy włączany na wszystkie godziny każdego dnia albo wyłączany (wariant B)
SCHEDULE_SWITCHES: Final = ("schedule_heat_storage",)
WRITABLE_SETTINGS: Final = frozenset({*NUMBER_SETTINGS, *SWITCH_SETTINGS, 1246, 1250, 1254})


@dataclass(frozen=True, kw_only=True)
class Spec:
    """One register entity / encja jednego rejestru."""

    address: int
    en: str
    pl: str
    platform: str = SENSOR
    enabled: bool = False  # enabled by default / domyślnie włączona
    states: str | None = None  # STATE_SETS key for enum sensors / klucz STATE_SETS dla enumów
    diagnostic: bool | None = None  # None: settings and unknown registers / ustawienia i nieznane
    problem: bool = False  # binary sensor with the problem class / klasa „problem”
    version: bool = False  # number + letter, e.g. "2u" / liczba + litera, np. „2u”
    unit: tuple[str, str] | None = None  # translated unit (EN, PL) / tłumaczona jednostka

    @property
    def key(self) -> str:
        return f"p{self.address}"


# raw value -> (state key, EN, PL) / surowa wartość -> (klucz stanu, EN, PL)
StateSet = dict[int, tuple[str, str, str]]

STATE_SETS: Final[dict[str, StateSet]] = {
    "controller_state": {
        0: ("not_known", "Unknown", "Nieznany"),
        1: ("standby", "Standby", "Czuwanie"),
        2: ("normal", "Normal operation", "Normalna praca"),
        3: ("manual", "Manual operation", "Praca ręczna"),
    },
    "sensor_status": {
        0: ("uncertain", "Uncertain measurement", "Pomiar niepewny"),
        1: ("ok", "Correct measurement", "Pomiar poprawny"),
        2: ("too_high_or_short", "Fault: too high or short circuit", "Awaria: za wysoka temperatura lub zwarcie"),
        3: ("too_low_or_open", "Fault: too low or open circuit", "Awaria: za niska temperatura lub rozwarcie"),
    },
    "unit_sensor_status": {
        0: ("uncertain", "Uncertain", "Niepewny"),
        1: ("ok", "OK", "OK"),
        4: ("failure", "Failure", "Awaria"),
    },
    "write_status": {
        0: ("writing_clock", "Writing date and time", "Zapis daty i czasu w toku"),
        1: ("clock_error", "Date and time write error", "Błąd zapisu daty i czasu"),
        2: ("writing_settings", "Writing settings", "Zapis parametrów w toku"),
        3: ("settings_error", "Settings write error", "Błąd zapisu parametrów"),
    },
    "installation": {
        number: (f"configuration_{number + 1}", f"Configuration {number + 1}", f"Konfiguracja {number + 1}")
        for number in range(9)
    },
    "heat_pump_mode": {
        0: ("hot_water", "Hot water", "CWU"),
        1: ("heating", "Heating", "CO"),
        2: ("hot_water_heating", "Hot water and heating", "CWU i CO"),
    },
    "heating_mode": {
        0: ("heating", "Heating", "Grzanie"),
        1: ("cooling", "Cooling", "Chłodzenie"),
    },
    "heat_pump_type": {
        0: ("10_kw", "10 kW", "10 kW"),
        1: ("13_kw", "13 kW", "13 kW"),
        2: ("geo", "GEO", "GEO"),
    },
    "circulation_mode": {
        0: ("continuous", "Continuous", "Ciągły"),
        1: ("intermittent", "Intermittent", "Przerywany"),
        2: ("comfort", "Comfort", "Komfort"),
    },
    "room_measurement": {
        0: ("sensor", "Temperature sensor (NTC5K)", "Czujnik temperatury (NTC5K)"),
        1: ("thermostat_open_heats", "Thermostat: open = heating, closed = cooling", "Termostat: rozwarcie grzanie, zwarcie chłodzenie"),
        2: ("thermostat_closed_heats", "Thermostat: closed = heating, open = cooling", "Termostat: zwarcie grzanie, rozwarcie chłodzenie"),
        3: ("thermostat_open_both", "Thermostat: open = heating or cooling", "Termostat: rozwarcie grzanie lub chłodzenie"),
        4: ("thermostat_closed_both", "Thermostat: closed = heating or cooling", "Termostat: zwarcie grzanie lub chłodzenie"),
    },
    "outdoor_sensor": {
        0: ("t14", "Sensor T14", "Czujnik T14"),
        1: ("ta", "Sensor Ta (outdoor unit)", "Czujnik Ta (jednostka zewnętrzna)"),
    },
    "mixing_valve": {
        0: ("none", "None", "Brak"),
        1: ("circuit", "Heating circuit (CO)", "CO"),
        2: ("installation", "Heating installation", "Instalacja CO"),
    },
    "heating_control": {
        0: ("manual", "Manual", "Ręczne"),
        1: ("curve", "Heating curve", "Według krzywej grzania"),
    },
}  # fmt: skip


def _s(address: int, en: str, pl: str, **kwargs: object) -> Spec:
    return Spec(address=address, en=en, pl=pl, **kwargs)  # type: ignore[arg-type]


def _on(address: int, en: str, pl: str, **kwargs: object) -> Spec:
    return Spec(address=address, en=en, pl=pl, platform=BINARY, **kwargs)  # type: ignore[arg-type]


def _enum(address: int, en: str, pl: str, states: str, **kwargs: object) -> Spec:
    return Spec(address=address, en=en, pl=pl, states=states, **kwargs)  # type: ignore[arg-type]


def _hidden(*addresses: int) -> list[Spec]:
    return [Spec(address=a, en="", pl="", platform=HIDDEN) for a in addresses]


def _reserved(address: int, word: str = "Reserved", slowo: str = "Rezerwa") -> Spec:
    return Spec(address=address, en=f"{word} {address}", pl=f"{slowo} {address}", diagnostic=True)


def _register(address: int, note_en: str = "", note_pl: str = "") -> Spec:
    en = f"Register {address}" + (f" ({note_en})" if note_en else "")
    pl = f"Rejestr {address}" + (f" ({note_pl})" if note_pl else "")
    return Spec(address=address, en=en, pl=pl, diagnostic=True)


_STATUS = "sensor_status"
_UNIT_STATUS = "unit_sensor_status"

# Outdoor unit 1 (PC1); unit 2 repeats it 50 addresses higher (see _UNIT2 below)
# Jednostka zewnętrzna 1 (PC1); jednostka 2 powtarza ją 50 adresów dalej (zob. _UNIT2)
_UNIT1: list[Spec] = [
    _s(300, "Air inlet temperature (Ta)", "Temperatura powietrza na wlocie (Ta)", enabled=True),
    _s(302, "Evaporator refrigerant temperature (Tp)", "Temperatura czynnika w parowniku (Tp)", enabled=True),
    _s(304, "Compressor discharge temperature (Td)", "Temperatura czynnika za sprężarką (Td)", enabled=True),
    _s(306, "Compressor suction temperature (Ts)", "Temperatura czynnika przed sprężarką (Ts)", enabled=True),
    _enum(308, "Air inlet sensor status (Ta)", "Status czujnika powietrza na wlocie (Ta)", _UNIT_STATUS, diagnostic=True),
    _enum(310, "Evaporator sensor status (Tp)", "Status czujnika parownika (Tp)", _UNIT_STATUS, diagnostic=True),
    _enum(312, "Discharge sensor status (Td)", "Status czujnika tłoczenia (Td)", _UNIT_STATUS, diagnostic=True),
    _enum(314, "Suction sensor status (Ts)", "Status czujnika ssania (Ts)", _UNIT_STATUS, diagnostic=True),
    _s(316, "Expansion valve EV1 opening", "Stopień otwarcia zaworu rozprężnego EV1", enabled=True, unit=("steps", "kroki")),
    _s(318, "Compressor current", "Prąd sprężarki", enabled=True),
    _s(320, "Supply voltage", "Napięcie zasilania", enabled=True),
    _s(322, "Compressor frequency", "Częstotliwość sprężarki", enabled=True),
    _enum(324, "Evaporating pressure sensor status", "Status czujnika ciśnienia parowania", _UNIT_STATUS, diagnostic=True),
    _s(326, "Evaporating pressure (LP)", "Ciśnienie parowania (LP)", enabled=True),
    _enum(328, "Condensing pressure sensor status", "Status czujnika ciśnienia skraplania", _UNIT_STATUS, diagnostic=True),
    _s(330, "Condensing pressure (HP)", "Ciśnienie skraplania (HP)", enabled=True),
    _on(332, "Defrosting", "Rozmrażanie", enabled=True),
    _reserved(342),
]  # fmt: skip


def _unit2(spec: Spec) -> Spec:
    """The same entity for outdoor unit 2 / ta sama encja dla jednostki zewnętrznej 2."""
    en = spec.en.replace("EV1", "EV2")
    pl = spec.pl.replace("EV1", "EV2")
    if spec.en.startswith("Reserved"):
        en, pl = f"Reserved {spec.address + 50}", f"Rezerwa {spec.address + 50}"
    else:
        en, pl = f"HP2 {en[0].lower()}{en[1:]}", f"PC2 {pl[0].lower()}{pl[1:]}"
    return Spec(
        address=spec.address + 50, en=en, pl=pl, platform=spec.platform, states=spec.states,
        unit=spec.unit,
        diagnostic=spec.diagnostic,
    )  # fmt: skip


_UNIT2 = [_unit2(spec) for spec in _UNIT1]

_SPECS: list[Spec] = [
    _register(76, "polled every 3 s", "odpytywany co 3 s"),
    _s(100, "Controller ID", "ID sterownika", diagnostic=True, enabled=True),
    _s(102, "Software version", "Wersja oprogramowania", diagnostic=True, version=True),
    _s(104, "Hardware version", "Wersja sprzętu", diagnostic=True, version=True),
    _s(106, "Serial number", "Numer seryjny", diagnostic=True, enabled=True),
    _s(110, "Module ID", "ID modułu", diagnostic=True, enabled=True),
    _s(112, "Update trigger", "Wyzwalacz aktualizacji", diagnostic=True),
    _s(114, "Update result", "Wynik aktualizacji", diagnostic=True),
    _s(116, "Module hardware version", "Wersja sprzętu modułu", diagnostic=True),
    _reserved(118),
    *_hidden(120, 121, 122, 123, 124, 125, 126, 127),  # clock: one timestamp sensor / zegar
    _enum(128, "Controller state", "Stan sterownika", "controller_state", enabled=True),
    _s(130, "Hot water temperature (T1)", "Temperatura CWU (T1)", enabled=True),
    _s(132, "Buffer temperature (T2)", "Temperatura bufora CO (T2)", enabled=True),
    _s(134, "Condenser inlet water temperature (T3)", "Temperatura wody na wlocie do skraplacza (T3)", enabled=True),
    _s(136, "Refrigerant temperature after condenser (T4)", "Temperatura czynnika za skraplaczem (T4)", enabled=True),
    _s(138, "Refrigerant temperature after second condenser (T5)", "Temperatura czynnika za drugim skraplaczem (T5)"),
    _s(140, "Condenser outlet water temperature (T6)", "Temperatura wody na wylocie ze skraplacza (T6)", enabled=True),
    # T7: the controller says "Temp. powrotu z CO1 / wlot DZ z GEO", the portal chart "powrót z instalacji
    # CO"; the register name ("wlot wody CWU do skraplacza") is not used (user's decision, 2026-12-13)
    # T7: sterownik „Temp. powrotu z CO1 / wlot DZ z GEO”, wykres portalu „powrót z instalacji CO”;
    # nazwy rejestru („wlot wody CWU do skraplacza”) nie używamy (decyzja użytkownika, 2026-12-13)
    _s(142, "Heating return temperature (T7)", "Temperatura powrotu z instalacji CO (T7)", enabled=True),
    _s(144, "Heat pump outlet water temperature (T8)", "Temperatura wody na wylocie z pompy ciepła (T8)", enabled=True),
    _s(146, "Circulation return temperature (T9)", "Temperatura powrotu cyrkulacji (T9)", enabled=True),
    _s(148, "Temperature T10", "Temperatura T10"),
    _s(150, "Temperature after mixing valve, circuit 1 (T11)", "Temperatura za mieszaczem obiegu CO1 (T11)", enabled=True),
    _s(152, "Room temperature, circuit 1 (T12)", "Temperatura pokojowa obiegu CO1 (T12)", enabled=True),
    _s(154, "Room temperature, circuit 2 (T13)", "Temperatura pokojowa obiegu CO2 (T13)", enabled=True),
    _s(156, "Outdoor temperature (T14)", "Temperatura zewnętrzna (T14)", enabled=True),
    _s(158, "Hot water condenser outlet temperature (T15)", "Temperatura wylotu wody za skraplaczem CWU (T15)"),
    _s(160, "Temperature T16", "Temperatura T16"),
    *[
        _enum(162 + 2 * (n - 1), f"Sensor T{n} status", f"Status czujnika T{n}", _STATUS, diagnostic=True)
        for n in range(1, 17)
    ],
    _s(194, "MG426 digital inputs", "Stan wejść cyfrowych MG426", diagnostic=True),
    *_hidden(196),  # operating state and bits / stan pracy i bity
    _s(200, "Compressor gear", "Bieg sprężarki", enabled=True),
    *[_s(199 + n, f"HP{n} compressor gear", f"Bieg sprężarki PC{n}") for n in range(2, 9)],
    *_hidden(208),  # output bits / bity wyjść
    _s(212, "Condenser pump gear", "Bieg pompy skraplacza", enabled=True),
    _s(214, "Condenser circulation pump P2 control", "Stopień wysterowania pompy obiegowej P2 skraplacza"),
    *_UNIT1,
    *_hidden(334, 336, 338, 340),  # bits / bity
    *_UNIT2,
    *_hidden(384, 386, 388, 390),  # bits / bity
    _s(399, "HP2 compressor control delta", "PC2 delta regulacji sprężarki", diagnostic=True),
    _s(400, "Condenser pump gear for heating (auto)", "Bieg pompy skraplacza dla CO (auto)", diagnostic=True),
    _s(401, "Condenser pump gear for hot water (auto)", "Bieg pompy skraplacza dla CWU (auto)", diagnostic=True),
    _s(402, "Evaporator protection range (auto)", "Zakres ochrony parownika (auto)", diagnostic=True),
    _s(403, "Compressor control range for heating (auto)", "Zakres regulacji sprężarki dla CO (auto)", diagnostic=True),
    _s(404, "Automatic heating block flag", "Flaga blokady auto CO", diagnostic=True),
    _s(406, "Automatic heating average", "Średnia auto CO", diagnostic=True),
    _s(408, "Hot water set temperature", "Temperatura ustawiona dla CWU", enabled=True),
    _s(410, "Set water temperature, circuit 1", "Temperatura wody grzewczej ustawiona dla CO1", enabled=True),
    _s(412, "Set water temperature, circuit 2", "Temperatura wody grzewczej ustawiona dla CO2"),
    *_hidden(414, 418, 422),  # alarm bits / bity alarmów
    _s(426, "MG426 alarms 4", "Alarmy MG426 4", diagnostic=True),
    _on(430, "Guest mode (state)", "Tryb gości (stan)"),
    _on(431, "Anti-legionella", "Antylegionella"),
    _on(432, "PV cooperation", "Współpraca z PV", enabled=True),
    _on(433, "Heat storage", "Magazyn ciepła", enabled=True),
    _on(434, "Defrosting (controller)", "Rozmrażanie (sterownik)"),
    _register(435),
    _s(436, "Defrost condition (bits)", "Warunek rozmrażania (bitowo)", diagnostic=True),
    *[_register(a) for a in range(437, 448)],
    _s(448, "Program version", "Wersja programu", diagnostic=True),
    _on(449, "Sensor T14 error", "Błąd czujnika T14", diagnostic=True, problem=True),
    _s(450, "Difference T6−T3", "Różnica T6−T3"),
    _s(452, "Maximum difference T6−T3 in this cycle", "Maksymalna różnica T6−T3 w bieżącym cyklu"),
    _register(454),
    _s(456, "SG Ready state", "Stan SG Ready", diagnostic=True),
    _on(458, "Hot water heating demand", "Żądanie grzania CWU"),
    _s(460, "Calculated compressor gear", "Wyliczony bieg sprężarki"),
    _on(462, "Manual defrost (state)", "Rozmrażanie ręczne (stan)"),
    _on(464, "Guest mode", "Tryb gości", enabled=True),
    _s(466, "Heating water temperature requested from compressor", "Temperatura wody grzewczej żądana od sprężarki"),
    _s(468, "Set water temperature, circuit 3", "Temperatura wody grzewczej ustawiona dla CO3"),
    _s(470, "Silent mode (state)", "Tryb cichy (stan)", diagnostic=True),
    _s(472, "Heat pump mode (written)", "Tryb pracy PC (zapis)", diagnostic=True),
    _register(474),
    _s(476, "Heat pump mode (read)", "Tryb pracy PC (odczyt)", diagnostic=True),
    _register(478),
    _register(480),
    _s(482, "Software version (day, month)", "Wersja oprogramowania (dzień, miesiąc)", diagnostic=True),
    _s(484, "HP1 outdoor unit software version", "Wersja oprogramowania jednostki zewnętrznej PC1", diagnostic=True),
    _s(486, "HP2 outdoor unit software version", "Wersja oprogramowania jednostki zewnętrznej PC2", diagnostic=True),
    _s(488, "Defrost condition", "Warunek rozmrażania", diagnostic=True),
    _enum(998, "Settings write status", "Status zapisu", "write_status", diagnostic=True),
]  # fmt: skip

# Settings (writable registers): shown read-only for now, writing is stage 6
# Nastawy (rejestry zapisywalne): na razie tylko do odczytu, zapis to etap 6
_SETTINGS: list[Spec] = [
    _on(1000, "Heat pump enabled", "Pompa ciepła włączona"),
    _enum(1002, "Installation configuration", "Konfiguracja instalacji", "installation", enabled=True),
    _enum(1004, "Heat pump operating mode", "Tryb pracy pompy ciepła", "heat_pump_mode"),
    _s(1006, "Compressor delay before lowering gear (heating)", "Sprężarka: zwłoka do obniżenia biegu dla CO"),
    _s(1008, "Second compressor start delay", "Opóźnienie dołączenia drugiej sprężarki"),
    _s(1010, "Evaporator protection: delay before raising delta", "Ochrona parownika: zwłoka do podniesienia delty"),
    _s(1012, "Hot water hysteresis", "Histereza załączenia CWU", enabled=True),
    _s(1014, "Compressor gear control delta (hot water)", "Sprężarka: delta regulacji biegów dla CWU"),
    _s(1016, "Defrost: time of difference T14−Tp (condition 7)", "Rozmrażanie: czas różnicy T14−Tp (warunek 7)"),
    _s(1018, "Defrost: difference T14−Tp at T14 = 10 °C (condition 6)", "Rozmrażanie: różnica T14−Tp przy T14 = 10 °C (warunek 6)"),
    _s(1020, "Outdoor temperature to stop hot water heating", "Temperatura zewnętrzna wyłączenia grzania CWU"),
    _s(1022, "Heating hysteresis", "Histereza załączenia CO"),
    _s(1024, "Defrost: COP drop (condition 5)", "Rozmrażanie: spadek COP (warunek 5)"),
    _s(1026, "Compressor: margin above demand (heating)", "Sprężarka: dodatek ponad żądanie dla CO"),
    _s(1028, "Outdoor sensor correction (T14)", "Korekta czujnika temperatury zewnętrznej (T14)"),
    _enum(1030, "Heating installation mode", "Tryb pracy instalacji CO", "heating_mode"),
    _s(1032, "Outdoor temperature to stop heating", "Temperatura zewnętrzna wyłączenia grzania CO"),
    _s(1034, "Condenser pump: delta to raise gear (heating)", "Pompa skraplacza: delta podniesienia biegu dla CO"),
    _s(1036, "Condenser pump minimum speed", "Pompa skraplacza: minimalne obroty"),
    _s(1038, "Condenser pump maximum speed", "Pompa skraplacza: maksymalne obroty"),
    _s(1040, "Condenser pump: delta to raise gear (hot water)", "Pompa skraplacza: delta podniesienia biegu dla CWU"),
    _s(1042, "Condenser pump: delay before raising gear", "Pompa skraplacza: opóźnienie podniesienia biegu"),
    _s(1044, "Heat pump type (code)", "Typ pompy ciepła (kod)"),
    _on(1046, "Manual defrost", "Rozmrażanie ręczne"),
    _s(1048, "Defrost: difference T14−Tp (condition 7)", "Rozmrażanie: różnica T14−Tp (warunek 7)"),
    _enum(1050, "Heat pump type", "Typ pompy ciepła", "heat_pump_type"),
    _on(1052, "Heating elements configured", "Konfiguracja grzałek CO i CWU"),
    _s(1054, "Compressor delay before raising gear (heating)", "Sprężarka: zwłoka do podniesienia biegu dla CO"),
    _s(1056, "Compressor gear setting", "Sprężarka: ustawienie biegu"),
    _on(1058, "Defrost algorithm in the G-426 controller", "Rozmrażanie: algorytm ze sterownika G-426"),
    _s(1060, "Cooling hysteresis", "Histereza załączenia chłodzenia"),
    _s(1062, "Condenser pump start temperature (monoblock protection)", "Pompa skraplacza: temperatura załączenia (ochrona monoblok)"),
    _s(1064, "Hot water: block time after compressor slow-down", "CWU: czas blokady po zmniejszeniu prędkości sprężarki"),
    _s(1066, "Hot water: block time after compressor speed-up", "CWU: czas blokady po zwiększeniu prędkości sprężarki"),
    _s(1068, "Condenser pump P1 minimum gear", "Minimalny bieg pompy skraplacza P1"),
    _s(1070, "Hot water set temperature, comfort", "Temperatura zadana CWU, komfort", enabled=True),
    _s(1072, "Hot water set temperature, eco", "Temperatura zadana CWU, ekonomiczny", enabled=True),
    _on(1074, "Circulation pump enabled", "Pompa cyrkulacyjna włączona"),
    _s(1076, "Circulation pump minimum start temperature", "Minimalna temperatura uruchomienia pompy cyrkulacyjnej"),
    _enum(1078, "Circulation pump mode", "Tryb pracy pompy cyrkulacyjnej", "circulation_mode"),
    _s(1080, "Circulation pump run time (intermittent)", "Czas pracy pompy cyrkulacyjnej (tryb przerywany)"),
    _s(1082, "Circulation pump pause (intermittent)", "Czas postoju pompy cyrkulacyjnej (tryb przerywany)"),
    *_hidden(1084, 1088, 1092, 1096, 1100, 1104),  # schedules / programy czasowe
    _on(1108, "Anti-legionella, term 1", "Antylegionella, termin 1"),
    _s(1110, "Anti-legionella term 1 start day", "Antylegionella, termin 1: dzień rozpoczęcia"),
    _s(1112, "Anti-legionella term 1 start hour", "Antylegionella, termin 1: godzina rozpoczęcia"),
    _on(1114, "Anti-legionella, term 2", "Antylegionella, termin 2"),
    _s(1116, "Anti-legionella term 2 start day", "Antylegionella, termin 2: dzień rozpoczęcia"),
    _s(1118, "Anti-legionella term 2 start hour", "Antylegionella, termin 2: godzina rozpoczęcia"),
    _on(1120, "Heating pumps off while heating hot water", "Wyłączenie pomp CO w czasie grzania CWU"),
    _enum(1122, "Room measurement, circuit 2", "Pomiar temperatury pokojowej CO2", "room_measurement"),
    _enum(1124, "Room measurement, circuit 3", "Pomiar temperatury pokojowej CO3", "room_measurement"),
    _s(1126, "Sensor T8 calibration", "Kalibracja czujnika T8"),
    _s(1128, "Sensor T12 calibration", "Kalibracja czujnika T12"),
    _s(1130, "Sensor T13 calibration", "Kalibracja czujnika T13"),
    _enum(1132, "Outdoor temperature sensor", "Czujnik temperatury zewnętrznej", "outdoor_sensor"),
    _s(1134, "Silent mode (schedule setting)", "Tryb cichy (program czasowy)"),
    *_hidden(1136),  # schedule / program czasowy
    _s(1140, "PV storage", "Magazyn PV"),
    _s(1142, "SG Ready storage", "Magazyn SG Ready"),
    _s(1144, "Fast heating and hot water switching", "Szybkie przełączanie CO-CWU"),
    _register(1146, "free", "wolny"),
    _register(1148, "free", "wolny"),
    _s(1150, "Compressor start gear (hot water)", "Bieg startu sprężarki dla CWU"),
    _s(1152, "Compressor start gear (heating)", "Bieg startu sprężarki dla CO"),
    _s(1154, "Defrost: COP drop time", "Rozmrażanie: czas spadku COP"),
    _on(1156, "Circuit 3 enabled", "Obieg CO3 włączony"),
    _s(1158, "Eco buffer", "Bufor EKO"),
    _on(1160, "Hot water heating enabled", "Grzanie CWU włączone", enabled=True),
    _enum(1162, "Mixing valve (configuration)", "Zawór mieszający (konfiguracja)", "mixing_valve", enabled=True),
    _s(1164, "PV cooperation (configuration)", "Współpraca z PV (konfiguracja)"),
    _s(1166, "Heating water correction in comfort mode", "Korekta temperatury wody grzewczej w trybie komfort"),
    _s(1168, "Condenser circulation pump 1 gear", "Bieg pompy obiegowej skraplacza 1"),
    _enum(1170, "Heating control", "Sposób sterowania instalacją CO", "heating_control"),
    _on(1172, "Circuit 1 enabled", "Obieg CO1 włączony"),
    _on(1174, "15-minute schedule", "Program czasowy 15 min"),
    _s(1176, "Room temperature, circuit 1, comfort", "Wymagana temperatura pokojowa CO1, komfort", enabled=True),
    _s(1178, "Room temperature, circuit 1, eco", "Wymagana temperatura pokojowa CO1, ekonomiczny", enabled=True),
    _s(1180, "Room temperature for cooling, circuit 1, comfort", "Wymagana temperatura pokojowa przy chłodzeniu CO1, komfort"),
    _s(1182, "Room temperature for cooling, circuit 1, eco", "Wymagana temperatura pokojowa przy chłodzeniu CO1, ekonomiczny"),
    _s(1184, "Room temperature hysteresis", "Histereza temperatury pokojowej"),
    _s(1186, "Set water temperature, circuit 1, comfort", "Temperatura zadana obwodu CO1, komfort"),
    _s(1188, "Set water temperature, circuit 1, eco", "Temperatura zadana obwodu CO1, ekonomiczny"),
    _s(1190, "Buffer margin, circuit 1", "Dodatek dla bufora do temperatury obwodu CO1"),
    _s(1192, "Heating curve, circuit 1", "Numer krzywej grzania obwodu CO1"),
    _s(1194, "Mixing valve run time", "Czas pracy zaworu mieszającego"),
    _s(1196, "Mixing valve pause", "Czas postoju zaworu mieszającego"),
    *_hidden(1198, 1202, 1206, 1210, 1214, 1218),  # schedules / programy czasowe
    _s(1222, "Curve correction, circuit 1", "Korekta krzywej obwodu CO1"),
    _s(1224, "Pump mode, circuit 1", "Tryb pracy pompy obiegowej CO1"),
    _s(1226, "Comfort 2 run time, circuit 1", "Czas pracy w trybie komfort 2 obwodu CO1"),
    _s(1228, "Comfort 2 pause, circuit 1", "Czas postoju w trybie komfort 2 obwodu CO1"),
    _s(1230, "Comfort 3 minimum return temperature, circuit 1", "Minimalna temperatura powrotu w trybie komfort 3 obwodu CO1"),
    _s(1232, "Comfort 3 supply temperature", "Temperatura zasilania w trybie komfort 3"),
    _s(1234, "Minimum supply temperature from curve, circuit 1", "Minimalna temperatura zasilania z krzywej obwodu CO1", enabled=True),
    _s(1236, "Maximum supply temperature from curve, circuit 1", "Maksymalna temperatura zasilania z krzywej obwodu CO1", enabled=True),
    _on(1238, "Pump P6 runs while cooling", "Praca pompy P6 podczas chłodzenia"),
    _s(1240, "Chilled water temperature for cooling", "Temperatura wody lodowej przy chłodzeniu"),
    _s(1242, "Time to change compressor delta", "Czas dla zmiany delty regulacji sprężarki"),
    _s(1244, "Margin to change compressor delta", "Naddatek temperatury dla zmiany delty regulacji sprężarki"),
    *_hidden(1246, 1250, 1254),  # schedules / programy czasowe
    _s(1258, "Heat storage water temperature (T2)", "Żądana temperatura wody magazynu ciepła (T2)", enabled=True),
    _s(1260, "Heater run time during heat storage", "Czas pracy grzałki podczas magazynowania ciepła"),
    _s(1262, "Maximum compressor gear for PV and heat storage", "Maksymalny bieg sprężarki dla PV i magazynu ciepła", enabled=True),
    _register(1264, "unknown", "znaczenie nieznane"),
    _s(1266, "Room temperature for cooling, circuit 2, eco", "Wymagana temperatura pokojowa przy chłodzeniu CO2, ekonomiczny"),
    _s(1268, "Room temperature for cooling, circuit 3, eco", "Wymagana temperatura pokojowa przy chłodzeniu CO3, ekonomiczny"),
    _on(1270, "Circuit 2 enabled", "Obieg CO2 włączony"),
    _s(1272, "Operating envelope point D, T6", "Koperta pracy: punkt D, T6"),
    _s(1274, "Room temperature, circuit 2, comfort", "Wymagana temperatura pokojowa CO2, komfort"),
    _s(1276, "Room temperature, circuit 2, eco", "Wymagana temperatura pokojowa CO2, ekonomiczny"),
    _s(1278, "Building temperature hysteresis", "Histereza temperatury obiektu"),
    _s(1280, "Set water temperature, circuit 2, comfort", "Temperatura zadana obwodu CO2, komfort"),
    _s(1282, "Set water temperature, circuit 2, eco", "Temperatura zadana obwodu CO2, ekonomiczny"),
    _s(1284, "Buffer margin, circuit 2", "Dodatek dla bufora do temperatury obwodu CO2"),
    _s(1286, "Heating curve, circuit 2", "Numer krzywej grzania obwodu CO2"),
    *_hidden(1288, 1292, 1296, 1300, 1304, 1308),  # schedules / programy czasowe
    _s(1312, "Curve correction, circuit 2", "Korekta krzywej obwodu CO2"),
    _s(1314, "Pump mode, circuit 2", "Tryb pracy pompy obiegowej CO2"),
    _s(1316, "Comfort 2 run time, circuit 2", "Czas pracy w trybie komfort 2 obwodu CO2"),
    _s(1318, "Comfort 2 pause, circuit 2", "Czas postoju w trybie komfort 2 obwodu CO2"),
    _s(1320, "Comfort 3 minimum return temperature, circuit 2", "Minimalna temperatura powrotu w trybie komfort 3 obwodu CO2"),
    _s(1322, "Minimum supply temperature from curve, circuit 2", "Minimalna temperatura zasilania z krzywej obwodu CO2"),
    _s(1324, "Maximum supply temperature from curve, circuit 2", "Maksymalna temperatura zasilania z krzywej obwodu CO2"),
    _s(1326, "Circuit 2 (configuration)", "Obieg CO2 (konfiguracja)"),
    _s(1328, "Circuit 3 (configuration)", "Obieg CO3 (konfiguracja)"),
    _on(1330, "Hot water circuit (configuration)", "Obieg CWU (konfiguracja)"),
    _s(1332, "Room temperature, circuit 3, comfort", "Wymagana temperatura pokojowa CO3, komfort"),
    _s(1334, "Room temperature, circuit 3, eco", "Wymagana temperatura pokojowa CO3, ekonomiczny"),
    _s(1336, "Evaporator protection deltaTo", "Zabezpieczenie parownika deltaTo"),
    _s(1338, "Evaporator protection Ho", "Zabezpieczenie parownika Ho"),
    _s(1340, "Evaporator protection timer", "Zabezpieczenie parownika: timer"),
    _s(1342, "Evaporator protection Zo", "Zabezpieczenie parownika Zo"),
    _s(1344, "Evaporator protection Two", "Zabezpieczenie parownika Two"),
    _s(1346, "Evaporator protection TpZo", "Zabezpieczenie parownika TpZo"),
    _s(1348, "Evaporator protection HpZo", "Zabezpieczenie parownika HpZo"),
    _s(1350, "Operating envelope point A, outdoor temperature", "Koperta pracy: punkt A, temperatura zewnętrzna"),
    _s(1352, "Operating envelope point A, T6", "Koperta pracy: punkt A, T6"),
    _s(1354, "Operating envelope point B, outdoor temperature", "Koperta pracy: punkt B, temperatura zewnętrzna"),
    _s(1356, "Operating envelope point B, T6", "Koperta pracy: punkt B, T6"),
    _s(1358, "Operating envelope point C, outdoor temperature", "Koperta pracy: punkt C, temperatura zewnętrzna"),
    _s(1360, "Operating envelope point C, T6", "Koperta pracy: punkt C, T6"),
    _s(1362, "Operating envelope point D, outdoor temperature", "Koperta pracy: punkt D, temperatura zewnętrzna"),
    _on(1364, "Automatic heating on and off", "Automatyczne włączanie i wyłączanie CO"),
    _s(1366, "Automatic heating temperature", "Temperatura trybu auto CO"),
    _s(1368, "Automatic heating half hysteresis", "Połowa histerezy trybu auto CO"),
    _on(1370, "Hot water heater enabled", "Grzałka CWU włączona"),
    _on(1372, "Guest mode (setting)", "Tryb gości (ustawienie)"),
    _on(1374, "Hot water boiler blocked in eco mode", "Blokada kotła CWU w trybie ekonomicznym"),
    _s(1376, "Hot water boiler temperature rise timer", "Timer przyrostów temperatury KCWU"),
    _s(1378, "Bivalent temperature, hot water (heater below it)", "Temperatura biwalentna CWU (grzałka poniżej)"),
    _reserved(1380),
    *_hidden(1390, 1394, 1398),  # schedules / programy czasowe
    _s(1402, "Outdoor temperature (T14) below which the heat pump program works", "Temperatura T14, poniżej której działa program czasowy PC"),
    _register(1404, "free", "wolny"),
    _register(1406, "free", "wolny"),
    _s(1408, "Compressor stop margin Tn (heating, schemes 8 and 6)", "Nadwyżka Tn do wyłączenia sprężarki CO (schematy 8 i 6)"),
    _on(1410, "Heating heater enabled", "Grzałka CO włączona"),
    _s(1412, "Heating boiler temperature rise timer", "Timer przyrostów temperatury KCO"),
    _s(1414, "Bivalent temperature, heating (heater below it)", "Temperatura biwalentna CO (grzałka poniżej)"),
    _s(1416, "Defrost condition 2 temperature Tp", "Tp dla warunku 2 rozmrażania"),
    _register(1418, "free", "wolny"),
    _register(1420, "free", "wolny"),
    _s(1422, "Heating pumps start temperature", "Temperatura uruchomienia pomp obiegowych CO"),
    _on(1424, "Heaters allowed above required T14 with compressor off", "Grzałki dozwolone powyżej wymaganej T14 przy wyłączonej sprężarce"),
    *_hidden(1426, 1430, 1434, 1438, 1442, 1446),  # schedules / programy czasowe
    _enum(1450, "Room measurement, circuit 1", "Pomiar temperatury pokojowej CO1", "room_measurement"),
]  # fmt: skip

SPECS: Final[dict[int, Spec]] = {spec.address: spec for spec in (*_SPECS, *_SETTINGS)}
# Writable settings are shown by default, also while writing is off: their sensors are the
# preview (user 2026-12-26) / nastawy do zapisu są domyślnie widoczne także przy wyłączonym
# zapisie: ich sensory służą do podglądu (użytkownik 2026-12-26)
for _address in WRITABLE_SETTINGS & SPECS.keys():
    SPECS[_address] = replace(SPECS[_address], enabled=True)


@dataclass(frozen=True)
class Bit:
    """One bit shown as a binary sensor / jeden bit jako czujnik dwustanowy."""

    en: str
    pl: str
    enabled: bool = False


@dataclass(frozen=True)
class BitGroup:
    """Bits of one register / bity jednego rejestru."""

    bits: tuple[Bit, ...]
    device_class: str | None = None  # "problem", "running" or None
    diagnostic: bool = False
    alarm: bool = False  # counted by the "Alarm" sensor / liczony przez czujnik „Alarm”
    skip_in_alarm: tuple[int, ...] = ()


def _bits(*items: tuple) -> tuple[Bit, ...]:
    return tuple(Bit(*item) for item in items)


def _unit_bits(unit: int, items: tuple[Bit, ...]) -> tuple[Bit, ...]:
    """Prefix bit names with the outdoor unit / przedrostek jednostki zewnętrznej."""
    return tuple(Bit(f"HP{unit}: {bit.en}", f"PC{unit}: {bit.pl}", bit.enabled) for bit in items)


_RELAYS_1 = _bits(
    ("HP switch", "Presostat wysokiego ciśnienia"),
    ("LP switch", "Presostat niskiego ciśnienia"),
    ("Condensate tray heater", "Grzałka tacy kondensatu"),
    ("Compressor crankcase heater", "Grzałka karteru sprężarki"),
    ("Crankcase heater (old protocol) or 4-way valve", "Grzałka karteru (stary protokół) lub zawór 4-drogowy"),
    ("Fan low speed", "Wentylator: niski bieg"),
    ("Fan high speed", "Wentylator: wysoki bieg"),
    ("4-way valve", "Zawór 4-drogowy"),
)  # fmt: skip
_RELAYS_2 = _bits(
    ("HP switch", "Presostat wysokiego ciśnienia"),
    ("LP switch", "Presostat niskiego ciśnienia"),
    ("Condensate tray heater", "Grzałka tacy kondensatu"),
    ("Compressor pre-heating", "Podgrzewanie sprężarki"),
    ("Compressor crankcase heater", "Grzałka karteru sprężarki"),
    ("Fan low speed", "Wentylator: niski bieg"),
    ("Fan high speed", "Wentylator: wysoki bieg"),
    ("4-way valve", "Zawór 4-drogowy"),
)
_PROTECTION_COMMON = (
    ("[P01] Main power supply protection", "[P01] Zabezpieczenie głównego zasilania"),
    ("[P02] Compressor power supply protection", "[P02] Zabezpieczenie zasilania sprężarki"),
    ("[P03] IPM module protection", "[P03] Zabezpieczenie modułu IPM"),
    ("[P04] Oil slugging protection", "[P04] Zabezpieczenie przed tworzeniem korków oleju"),
    ("[P05] Wrong refrigerant pressure protection", "[P05] Zabezpieczenie niewłaściwego ciśnienia w układzie chłodniczym"),
    ("[P06] High refrigerant pressure", "[P06] Wysokie ciśnienie w układzie chłodniczym"),
)  # fmt: skip
_PROTECTION_1 = _bits(
    *_PROTECTION_COMMON,
    ("[P07] Compressor oil pre-heating", "[P07] Wstępne podgrzanie oleju w sprężarce"),
    ("[P08] Discharge temperature too high", "[P08] Zbyt wysoka temperatura tłoczenia"),
    ("[P09] Evaporator temperature protection", "[P09] Zabezpieczenie temperatury parownika"),
    ("[P10] AC voltage out of range", "[P10] Napięcie AC poza dopuszczalnym zakresem"),
    ("[P11] Outdoor temperature out of operating range", "[P11] Temperatura zewnętrzna poza zakresem pracy"),
    ("[P12] Compressor speed limited by outdoor temperature", "[P12] Ograniczenie prędkości sprężarki przez temperaturę zewnętrzną"),
    ("[P13] CN contact open", "[P13] Rozwarty styk CN"),
)  # fmt: skip
_PROTECTION_2 = _bits(
    *_PROTECTION_COMMON,
    ("First start pre-heating protection", "Ochrona: podgrzewanie przy pierwszym starcie"),
    ("[P08] Discharge temperature too high", "[P08] Zbyt wysoka temperatura tłoczenia"),
    ("Evaporator sensor protection", "Ochrona czujnika temperatury parownika"),
    ("AC voltage too high or too low", "Napięcie AC za wysokie lub za niskie"),
    ("Compressor protection by outdoor temperature", "Ochrona sprężarki przez temperaturę zewnętrzną"),
    ("[E12] Frequency limited by outdoor temperature", "[E12] Ograniczenie częstotliwości przez temperaturę zewnętrzną"),
    ("Low pressure switch bridged", "Mostek presostatu niskiego ciśnienia"),
)  # fmt: skip
_FAILURES_COMMON = (
    ("[F01] Air inlet sensor failure (Ta)", "[F01] Błąd czujnika temperatury wlotu powietrza (Ta)"),
    ("[F02] Evaporator sensor failure (Tp)", "[F02] Błąd czujnika temperatury parownika (Tp)"),
    ("[F03] Discharge sensor failure (Td)", "[F03] Błąd czujnika temperatury tłoczenia (Td)"),
    ("[F04] Suction sensor failure (Ts)", "[F04] Błąd czujnika temperatury ssania (Ts)"),
    ("[F05] Evaporating pressure sensor failure", "[F05] Błąd czujnika ciśnienia parowania"),
    ("[F06] Condensing pressure sensor failure", "[F06] Błąd czujnika ciśnienia skraplania"),
    ("[F07] High pressure switch open", "[F07] Rozwarcie presostatu wysokiego ciśnienia"),
)  # fmt: skip
_FAILURES_1 = _bits(
    *_FAILURES_COMMON,
    ("[F07] Low pressure switch open", "[F07] Rozwarcie presostatu niskiego ciśnienia"),
    ("[F08] Fan A power failure", "[F08] Błąd zasilania wentylatora A"),
    ("[F09] Fan B power failure", "[F09] Błąd zasilania wentylatora B"),
    ("[F10] Evaporating pressure failure", "[F10] Błąd ciśnienia parowania"),
    ("[F11] Condensing pressure failure", "[F11] Błąd ciśnienia skraplania"),
)
_FAILURES_2 = _bits(
    *_FAILURES_COMMON,
    ("Low pressure side failure", "Błąd po stronie niskiego ciśnienia"),
    ("[F08] Fan A power failure", "[F08] Błąd zasilania wentylatora A"),
    ("Fan B failure", "Błąd wentylatora B"),
    ("Evaporating pressure failure", "Błąd ciśnienia parowania"),
    ("Condensing pressure failure", "Błąd ciśnienia skraplania"),
    ("Flow switch protection (cooling or defrost)", "Ochrona czujnika przepływu (chłodzenie lub rozmrażanie)"),
)  # fmt: skip
_ERRORS_TAIL = (
    ("[E06] DC voltage out of range", "[E06] Napięcie DC poza zakresem pracy"),
    ("[E07] AC current failure", "[E07] Błąd natężenia prądu AC"),
    ("[E08] EEPROM memory failure", "[E08] Błąd pamięci EEPROM"),
)
_ERRORS_1 = _bits(
    ("[E01] Communication error between heat pump units", "[E01] Błąd komunikacji pomiędzy jednostkami pompy ciepła"),
    ("[E02] Outdoor unit communication error", "[E02] Błąd komunikacji w jednostce zewnętrznej"),
    ("[E03] Compressor supply failure (short or open circuit)", "[E03] Błąd zasilania sprężarki (zwarcie lub przerwany obwód)"),
    ("[E04] Compressor supply failure (overload)", "[E04] Błąd zasilania sprężarki (przeciążenie)"),
    ("[E05] IPM module or compressor driver failure", "[E05] Błąd modułu IPM lub sterownika sprężarki"),
    *_ERRORS_TAIL,
)  # fmt: skip
_ERRORS_2 = _bits(
    ("Master and slave communication failure", "Błąd komunikacji master i slave"),
    ("[E02] Outdoor unit communication error", "[E02] Błąd komunikacji w jednostce zewnętrznej"),
    ("Compressor phase current failure (open or short circuit)", "Błąd prądu fazowego sprężarki (rozwarcie lub zwarcie)"),
    ("Compressor phase current overload", "Przeciążenie prądu fazowego sprężarki"),
    ("Compressor driver failure", "Błąd sterownika sprężarki"),
    *_ERRORS_TAIL,
)  # fmt: skip

BITS: Final[dict[int, BitGroup]] = {
    196: BitGroup(_bits(
        ("Heating", "Grzanie CO", True),
        ("Hot water heating", "Grzanie CWU", True),
        ("Low temperature for heating", "Niska temperatura dla CO"),
        ("Low temperature for hot water", "Niska temperatura dla CWU"),
        ("Heat pump off", "Pompa ciepła wyłączona"),
        ("[C01] Condenser freeze protection in cooling, level 1", "[C01] Ochrona skraplacza przed zamarznięciem przy chłodzeniu, poziom 1"),
        ("[C01] Condenser freeze protection in cooling, level 2", "[C01] Ochrona skraplacza przed zamarznięciem przy chłodzeniu, poziom 2"),
        ("[C02] Cooling blocked", "[C02] Blokada chłodzenia"),
        ("Outlet temperature too high", "Za wysoka temperatura na wyjściu"),
        ("Outlet temperature too low", "Za niska temperatura na wyjściu"),
        ("No flow", "Brak przepływu"),
        ("Heat pump protection: water too cold", "Ochrona PC: zbyt niska temperatura wody"),
        ("High tariff", "Wysoka taryfa", True),
        ("High tariff (helper)", "Wysoka taryfa (zmienna pomocnicza)"),
    )),
    208: BitGroup(_bits(
        ("Condenser pump P1", "Pompa skraplacza P1", True),
        ("Condenser circulation pump P2", "Pompa obiegowa skraplacza P2"),
        ("Condenser pump P3", "Pompa skraplacza P3"),
        ("Valve ZT2: hot water", "Zawór ZT2: CWU", True),
        ("Hot water circulation pump", "Pompa cyrkulacyjna CWU", True),
        ("Circuit 1 pump", "Pompa obiegu CO1", True),
        ("Mixing valve opening", "Zawór mieszający: otwieranie"),
        ("Mixing valve closing", "Zawór mieszający: zamykanie"),
        ("Circuit 2 pump", "Pompa obiegu CO2"),
        ("Valve ZT2: cooling", "Zawór ZT2: chłodzenie"),
        ("Circuit 3 pump", "Pompa obiegu CO3"),
        ("Hot water heater", "Grzałka CWU", True),
        ("Heating heater", "Grzałka CO", True),
    ), device_class="running"),
    334: BitGroup(_unit_bits(1, _RELAYS_1), device_class="running", diagnostic=True),
    336: BitGroup(_unit_bits(1, _PROTECTION_1), device_class="problem", diagnostic=True),
    338: BitGroup(_unit_bits(1, _FAILURES_1), device_class="problem", diagnostic=True, alarm=True),
    340: BitGroup(_unit_bits(1, _ERRORS_1), device_class="problem", diagnostic=True, alarm=True),
    384: BitGroup(_unit_bits(2, _RELAYS_2), device_class="running", diagnostic=True),
    386: BitGroup(_unit_bits(2, _PROTECTION_2), device_class="problem", diagnostic=True),
    388: BitGroup(_unit_bits(2, _FAILURES_2), device_class="problem", diagnostic=True, alarm=True),
    390: BitGroup(_unit_bits(2, _ERRORS_2), device_class="problem", diagnostic=True, alarm=True),
    414: BitGroup(_bits(
        ("[G01] Indoor electronics communication error", "[G01] Błąd komunikacji elektroniki jednostki wewnętrznej"),
        ("G923 version error", "Błąd wersji G923"),
        ("[G03] Communication error with HP1", "[G03] Błąd komunikacji z PC1"),
        ("[G04] Communication error with HP2", "[G04] Błąd komunikacji z PC2"),
        *((f"HP{n} communication error", f"Błąd komunikacji z PC{n}") for n in range(3, 9)),
        *((f"Error reported by HP{n}", f"Błąd zgłoszony przez PC{n}") for n in range(1, 9)),
    ), device_class="problem", diagnostic=True, alarm=True),
    418: BitGroup(_bits(
        ("[S01] Hot water sensor failure (T1)", "[S01] Błąd czujnika temperatury CWU (T1)"),
        ("[S02] Buffer sensor failure (T2)", "[S02] Błąd czujnika temperatury bufora CO (T2)"),
        ("[S03] Condenser inlet sensor failure (T3)", "[S03] Błąd czujnika temperatury wody na wlocie do skraplacza (T3)"),
        ("[S04] HP1 condenser refrigerant sensor failure (T4)", "[S04] Błąd czujnika temperatury czynnika w skraplaczu PC1 (T4)"),
        ("[S05] HP2 condenser refrigerant sensor failure (T5)", "[S05] Błąd czujnika temperatury czynnika w skraplaczu PC2 (T5)"),
        ("[S06] Condenser outlet sensor failure (T6)", "[S06] Błąd czujnika temperatury wody na wylocie ze skraplacza (T6)"),
        ("[S07] Circuit 1 return sensor failure (T7)", "[S07] Błąd czujnika temperatury powrotu obiegu CO1 (T7)"),
        ("[S09] Circulation return sensor failure (T9)", "[S09] Błąd czujnika temperatury powrotu cyrkulacji (T9)"),
        ("[S11] Mixing valve sensor failure (T11)", "[S11] Błąd czujnika temperatury za mieszaczem CO (T11)"),
        ("Bootloader", "Bootloader"),
        ("[S11] Mixing valve sensor failure (T11), second bit", "[S11] Błąd czujnika temperatury za mieszaczem CO (T11), drugi bit"),
        ("[S12] Circuit 1 room sensor failure (T12)", "[S12] Błąd czujnika temperatury pokojowej obiegu CO1 (T12)"),
        ("[S13] Circuit 2 room sensor failure (T13)", "[S13] Błąd czujnika temperatury pokojowej obiegu CO2 (T13)"),
        ("Outdoor sensor failure (T14)", "Błąd czujnika temperatury zewnętrznej (T14)"),
        ("No flow (alarm)", "Brak przepływu (alarm)"),
        ("Sensor T16 failure", "Błąd czujnika T16"),
    ), device_class="problem", diagnostic=True, alarm=True, skip_in_alarm=(9,)),
    422: BitGroup(_bits(
        ("[C01] Condenser freeze protection in cooling, level 2 (alarm)", "[C01] Ochrona skraplacza przed zamarznięciem przy chłodzeniu, poziom 2 (alarm)"),
        ("[C02] Cooling blocked (alarm)", "[C02] Blokada chłodzenia (alarm)"),
        ("Outlet overheating", "Przegrzanie na wylocie"),
        ("[S15] No flow", "[S15] Brak przepływu"),
        ("Low water temperature T3", "Niska temperatura wody T3"),
    ), device_class="problem", diagnostic=True, alarm=True),
}  # fmt: skip


@dataclass(frozen=True)
class ScheduleSpec:
    """Hourly program: one register per day group / program godzinowy: rejestr na grupę dni.

    ``registers`` is (Mon-Fri, Sat, Sun) or one register for every day.
    ``registers`` to (Pn-Pt, So, Nd) albo jeden rejestr na wszystkie dni.
    """

    key: str
    en: str
    pl: str
    registers: tuple[int, ...]
    enabled: bool = False


SCHEDULES: Final[tuple[ScheduleSpec, ...]] = (
    ScheduleSpec("schedule_hot_water", "Hot water program (on)", "Program czasowy CWU (włączenie)", (1084, 1088, 1092)),
    ScheduleSpec("schedule_hot_water_comfort", "Hot water program (comfort)", "Program czasowy CWU (komfort)", (1096, 1100, 1104)),
    ScheduleSpec("schedule_silent", "Silent mode program", "Program czasowy trybu cichego", (1136,)),
    ScheduleSpec("schedule_circuit_1", "Circuit 1 program (on)", "Program czasowy CO1 (włączenie)", (1198, 1202, 1206)),
    ScheduleSpec("schedule_circuit_1_comfort", "Circuit 1 program (comfort)", "Program czasowy CO1 (komfort)", (1210, 1214, 1218)),
    ScheduleSpec("schedule_heat_storage", "Heat storage program", "Program czasowy magazynu ciepła", (1246, 1250, 1254), enabled=True),
    ScheduleSpec("schedule_circuit_2", "Circuit 2 program (on)", "Program czasowy CO2 (włączenie)", (1288, 1292, 1296)),
    ScheduleSpec("schedule_circuit_2_comfort", "Circuit 2 program (comfort)", "Program czasowy CO2 (komfort)", (1300, 1304, 1308)),
    ScheduleSpec("schedule_heat_pump", "Heat pump program (low outdoor temperature)", "Program czasowy PC (niska temperatura zewnętrzna)", (1390, 1394, 1398)),
    ScheduleSpec("schedule_circuit_3", "Circuit 3 program (on)", "Program czasowy CO3 (włączenie)", (1426, 1430, 1434)),
    ScheduleSpec("schedule_circuit_3_comfort", "Circuit 3 program (comfort)", "Program czasowy CO3 (komfort)", (1438, 1442, 1446)),
)  # fmt: skip


@dataclass(frozen=True)
class ScheduleMode:
    """Mode of a program pair, like the ekontrol portal's "program mode": inactive when the
    on-program is off now, comfort when the comfort program is on too, eco otherwise.

    Tryb pary programów, jak „tryb programu czasowego” w portalu ekontrol: nieaktywny, gdy
    program włączenia jest teraz wyłączony, komfort, gdy włączony jest też program komfortu,
    w przeciwnym razie ekonomiczny.
    """

    key: str
    en: str
    pl: str
    on: str  # key of the on-program / klucz programu włączenia
    comfort: str  # key of the comfort program / klucz programu komfortu
    enabled: bool = False


SCHEDULE_MODES: Final[tuple[ScheduleMode, ...]] = (
    ScheduleMode("schedule_mode_hot_water", "Hot water program mode", "Tryb programu czasowego CWU", "schedule_hot_water", "schedule_hot_water_comfort", enabled=True),
    ScheduleMode("schedule_mode_circuit_1", "Circuit 1 program mode", "Tryb programu czasowego CO1", "schedule_circuit_1", "schedule_circuit_1_comfort", enabled=True),
    ScheduleMode("schedule_mode_circuit_2", "Circuit 2 program mode", "Tryb programu czasowego CO2", "schedule_circuit_2", "schedule_circuit_2_comfort"),
)  # fmt: skip
SCHEDULE_MODE_STATES: Final[dict[str, tuple[str, str]]] = {
    "inactive": ("Inactive", "Nieaktywny"),
    "eco": ("Eco", "Ekonomiczny"),
    "comfort": ("Comfort", "Komfort"),
}

# Room temperature inputs that can be thermostats: input register -> mode register
# Wejścia temperatury pokojowej, które mogą być termostatami: rejestr wejścia -> rejestr trybu
ROOM_INPUTS: Final[dict[int, int]] = {152: 1450, 154: 1122}
# Modes in which a closed contact means heating (see STATE_SETS["room_measurement"])
# Tryby, w których zwarty styk oznacza grzanie
CLOSED_HEATS: Final = frozenset({2, 4})
T15_INPUT: Final = 158
# Year (from 2000), month, day, hour, minute; seconds are left out on purpose
# Rok (od 2000), miesiąc, dzień, godzina, minuta; sekundy celowo pominięte
CLOCK_REGISTERS: Final = (120, 121, 122, 124, 125)
OPERATING_STATE_REGISTER: Final = 196

# Entities that are not one register / encje, które nie są jednym rejestrem
EXTRA: Final[dict[str, dict[str, tuple[str, str]]]] = {
    "sensor": {
        "operating_state": ("Operating state", "Stan pracy"),
        "controller_clock": ("Controller time", "Czas sterownika"),
        "last_data": ("Last data", "Ostatnie dane"),
    },
    "binary_sensor": {
        "connection": ("Connection", "Połączenie"),
        "alarm": ("Alarm", "Alarm"),
        "p152_thermostat": (
            "Room thermostat, circuit 1 (T12)",
            "Termostat pokojowy obiegu CO1 (T12)",
        ),
        "p154_thermostat": (
            "Room thermostat, circuit 2 (T13)",
            "Termostat pokojowy obiegu CO2 (T13)",
        ),
        "p158_contact": ("Flow switch S15", "Czujnik przepływu S15"),
    },
}
OPERATING_STATES: Final[dict[str, tuple[str, str]]] = {
    "ready": ("Ready", "Gotowość"),
    "heating": ("Heating", "Grzanie CO"),
    "hot_water": ("Hot water heating", "Grzanie CWU"),
    "off": ("Heat pump off", "Pompa ciepła wyłączona"),
}


def translations(language: str) -> dict[str, dict[str, dict[str, object]]]:
    """The "entity" section of translations/<language>.json / sekcja „entity” tłumaczeń."""
    index = {"en": 0, "pl": 1}[language]
    sensor: dict[str, dict[str, object]] = {}
    binary: dict[str, dict[str, object]] = {}
    number: dict[str, dict[str, object]] = {}
    switch: dict[str, dict[str, object]] = {}
    for address in NUMBER_SETTINGS:
        setting = SPECS[address]
        number[setting.key] = {"name": setting.en if index == 0 else setting.pl}
    for address, names in SWITCH_SETTINGS.items():
        setting = SPECS[address]
        en, pl = names or (setting.en, setting.pl)
        switch[setting.key] = {"name": en if index == 0 else pl}
    for schedule in SCHEDULES:
        if schedule.key in SCHEDULE_SWITCHES:
            switch[schedule.key] = {"name": schedule.en if index == 0 else schedule.pl}
    for spec in SPECS.values():
        if spec.platform == HIDDEN:
            continue
        entry: dict[str, object] = {"name": spec.en if index == 0 else spec.pl}
        if spec.unit:
            entry["unit_of_measurement"] = spec.unit[index]
        if spec.states:
            entry["state"] = {key: texts[index] for key, *texts in STATE_SETS[spec.states].values()}
        (binary if spec.platform == BINARY else sensor)[spec.key] = entry
    for address, group in BITS.items():
        for bit, item in enumerate(group.bits):
            binary[f"p{address}_{bit}"] = {"name": item.en if index == 0 else item.pl}
    for schedule in SCHEDULES:
        binary[schedule.key] = {"name": schedule.en if index == 0 else schedule.pl}
    for key, names in EXTRA["sensor"].items():
        sensor[key] = {"name": names[index]}
    sensor["operating_state"]["state"] = {
        key: names[index] for key, names in OPERATING_STATES.items()
    }
    for mode in SCHEDULE_MODES:
        sensor[mode.key] = {
            "name": mode.en if index == 0 else mode.pl,
            "state": {key: names[index] for key, names in SCHEDULE_MODE_STATES.items()},
        }
    for key, names in EXTRA["binary_sensor"].items():
        binary[key] = {"name": names[index]}
    return {
        "binary_sensor": dict(sorted(binary.items(), key=_natural)),
        "number": dict(sorted(number.items(), key=_natural)),
        "sensor": dict(sorted(sensor.items(), key=_natural)),
        "switch": dict(sorted(switch.items(), key=_natural)),
    }


def _natural(item: tuple[str, object]) -> tuple[int, int, str]:
    """Sort p2 before p10, named keys last / p2 przed p10, nazwane klucze na końcu."""
    key = item[0]
    address, _, rest = key[1:].partition("_")
    if key.startswith("p") and address.isdigit():
        return (int(address), int(rest) if rest.isdigit() else -1, key)
    return (1_000_000, 0, key)
