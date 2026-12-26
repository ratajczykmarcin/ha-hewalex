"""Register map of the Hewalex PCCO heat pump (controller G-426).

Mapa rejestrów pompy ciepła Hewalex PCCO (sterownik G-426).

Registers are byte addresses on the controller; multi-byte values are little-endian.
Rejestry to adresy bajtów w sterowniku; wartości wielobajtowe są little-endian.

Source: parameter list of the original Node-RED flow (taken from the manufacturer's portal),
corrected with real bus captures (2026-12-09). The manufacturer's "multiplier" is sometimes
wrong, so every correction below was checked on data.
Źródło: lista parametrów z pierwotnego flow Node-RED (pochodząca z portalu producenta),
poprawiona na podstawie nagrań magistrali (2026-12-09). „multiplier” producenta bywa błędny,
więc każda poprawka została sprawdzona na danych.

Corrections vs. the Node-RED list / poprawki względem listy Node-RED:
    - scale 0.1 (not 1): 1022, 1026, 1028, 1048, 1060 (confirmed by the user / potwierdzone)
    - scale 1 (not 0.1): 1286 (heating curve number / numer krzywej)
    - 1082 little-endian (Node-RED read it big-endian / Node-RED czytał big-endian)
    - 196, 208 four-byte bit fields / czterobajtowe pola bitowe
    - 200-207 one byte each / po jednym bajcie
    - 330 is a pressure, not an enum / to ciśnienie, nie lista wartości
    - 76 added: polled by ekontrol every ~2 s / dodany: odpytywany przez ekontrol co ok. 2 s
    - names updated from the ekontrol list of 2026; new 1350-1360 (operating envelope)
      nazwy zaktualizowane wg listy ekontrol 2026; nowe 1350-1360 (koperta pracy)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# Raw value of a temperature input without a sensor (-50.0 C)
# Surowa wartość wejścia temperatury bez czujnika (-50,0 °C)
NO_SENSOR_RAW = -500


def format_version(raw: int) -> str:
    """Version stored as a number and a letter, e.g. 0x7502 -> "2u".

    Wersja zapisana jako liczba i litera, np. 0x7502 -> "2u".

    Low byte = number, high byte = ASCII letter (checked 2026-12-13: software 0x7502 is "2u"
    in the ekontrol portal). Other values are returned as plain numbers.
    Młodszy bajt = liczba, starszy = litera ASCII (sprawdzone 2026-12-13: oprogramowanie
    0x7502 to w portalu ekontrol „2u”). Inne wartości są zwracane jako zwykłe liczby.
    """
    number, letter = raw & 0xFF, raw >> 8 & 0xFF
    if letter == 0:
        return str(number)
    if chr(letter).isascii() and chr(letter).isalpha():
        return f"{number}{chr(letter)}"
    return str(raw)


class RegType(StrEnum):
    """Binary type of a register / typ binarny rejestru."""

    U8 = "u8"
    U16 = "u16"
    I16 = "i16"
    U32 = "u32"

    @property
    def size(self) -> int:
        """Size in bytes / rozmiar w bajtach."""
        return _SIZES[self]

    @property
    def signed(self) -> bool:
        """True for signed types / prawda dla typów ze znakiem."""
        return self is RegType.I16


_SIZES = {RegType.U8: 1, RegType.U16: 2, RegType.I16: 2, RegType.U32: 4}


class Kind(StrEnum):
    """How the raw value is interpreted / jak interpretować surową wartość."""

    NUMBER = "number"
    ENUM = "enum"  # value -> option text / wartość -> tekst opcji
    BITS = "bits"  # bit field with descriptions / pole bitowe z opisami
    SCHEDULE = "schedule"  # 24 bits = hours 00-01 ... 23-24 / 24 bity = godziny


@dataclass(frozen=True, slots=True, eq=False)
class Register:
    """One register of the controller / jeden rejestr sterownika."""

    address: int
    type: RegType
    name: str
    scale: float = 1.0
    unit: str | None = None
    kind: Kind = Kind.NUMBER
    options: dict[int, str] | None = None
    bits: tuple[str, ...] | None = None
    writable: bool = False

    @property
    def size(self) -> int:
        """Size in bytes / rozmiar w bajtach."""
        return self.type.size

    @property
    def end(self) -> int:
        """First address after this register / pierwszy adres za rejestrem."""
        return self.address + self.type.size

    def raw_from(self, data: bytes) -> int:
        """Raw integer from exactly ``size`` bytes / surowa liczba z dokładnie ``size`` bajtów."""
        if len(data) != self.size:
            raise ValueError(f"register {self.address} needs {self.size} bytes, got {len(data)}")
        return int.from_bytes(data, "little", signed=self.type.signed)

    def value_from_raw(self, raw: int) -> int | float:
        """Scaled value / wartość po przeskalowaniu."""
        if self.scale == 1.0:
            return raw
        return round(raw * self.scale, 3)

    def raw_from_value(self, value: float) -> int:
        """Raw integer for a scaled value / surowa liczba dla wartości po przeskalowaniu."""
        return round(value / self.scale)

    def raw_to_bytes(self, raw: int) -> bytes:
        """Bytes of a raw value, for a write; OverflowError if it does not fit.

        Bajty surowej wartości do zapisu; OverflowError, gdy się nie mieści.
        """
        return raw.to_bytes(self.size, "little", signed=self.type.signed)


# Shared option dictionaries / wspólne słowniki opcji
SENSOR_STATUS = {
    0: "pomiar niepewny",
    1: "pomiar poprawny",
    2: "awaria: za wysoka temperatura lub zwarcie",
    3: "awaria: za niska temperatura lub rozwarcie",
}
HP_SENSOR_STATUS = {0: "niepewny", 1: "OK", 4: "awaria"}
NO_YES = {0: "nie", 1: "tak"}

T = RegType
K = Kind
R = Register

# fmt: off
PCCO_REGISTERS: tuple[Register, ...] = (
    R(76, T.U16, 'Flaga odpytywana przez ekontrol co ok. 3 s (znaczenie nieznane)'),
    R(100, T.I16, 'ID sterownika'),
    R(102, T.I16, 'Wersja oprogramowania'),
    R(104, T.I16, 'Wersja hardware'),
    R(106, T.U32, 'Numer seryjny'),
    R(110, T.U16, 'ID modulu'),
    R(112, T.I16, 'Trigger Updateu', writable=True),
    R(114, T.I16, 'Rezultat updateu', writable=True),
    R(116, T.U8, 'Wersja hardwareowa modułu', writable=True),
    R(118, T.I16, 'Rezerwa'),
    R(120, T.U8, 'Zegar - rok (od 2000)', writable=True),
    R(121, T.U8, 'Zegar - miesiąc', writable=True),
    R(122, T.U8, 'Zegar - dzień', writable=True),
    # Weekday: 0 = Monday (checked 2026-12-09/10; the manufacturer list says 0 = Sunday)
    # Dzień tygodnia: 0 = poniedziałek (sprawdzone 2026-12-09/10; lista producenta: 0 = niedziela)
    R(123, T.U8, 'Zegar - dzień tygodnia', kind=K.ENUM, options={0: 'poniedziałek', 1: 'wtorek', 2: 'środa', 3: 'czwartek', 4: 'piątek', 5: 'sobota', 6: 'niedziela'}, writable=True),
    R(124, T.U8, 'Zegar - godzina', writable=True),
    R(125, T.U8, 'Zegar - minuta', writable=True),
    R(126, T.U8, 'Zegar - sekunda', writable=True),
    R(127, T.U8, 'Zegar - rezerwa'),
    R(128, T.U16, 'Stan kontrolera', kind=K.ENUM, options={0: 'nieznany', 1: 'standby', 2: 'normalna praca', 3: 'praca ręczna'}),
    R(130, T.I16, 'temp. CWU - T1', scale=0.1, unit='°C'),
    R(132, T.I16, 'temp. bufor CO- T2', scale=0.1, unit='°C'),
    R(134, T.I16, 'temp. wody na wlocie do skraplacza - T3', scale=0.1, unit='°C'),
    R(136, T.I16, 'temp. czynnika za skraplaczem - T4', scale=0.1, unit='°C'),
    R(138, T.I16, 'temp. czynnika za drugim skraplaczem - T5', scale=0.1, unit='°C'),
    R(140, T.I16, 'temp. wody na wylocie ze skraplacza - T6', scale=0.1, unit='°C'),
    R(142, T.I16, 'Temperatura T7 wlotu wody CWU do skraplacza', scale=0.1, unit='°C'),
    R(144, T.I16, 'temp. wody na wylocie z pompy ciepła - T8', scale=0.1, unit='°C'),
    R(146, T.I16, 'Temperatura T9 powrotu cyrkulacji', scale=0.1, unit='°C'),
    R(148, T.I16, 'Temperatura T10', scale=0.1, unit='°C'),
    R(150, T.I16, 'Temperatura T11 za mieszaczem obiegu CO1', scale=0.1, unit='°C'),
    R(152, T.I16, 'temp. pokojowa obiegu CO1 - T12', scale=0.1, unit='°C'),
    R(154, T.I16, 'temp. pokojowa obiegu CO2 - T13', scale=0.1, unit='°C'),
    R(156, T.I16, 'temp. zewnętrzna - T14', scale=0.1, unit='°C'),
    R(158, T.I16, 'temp. T15 (u użytkownika czujnik przepływu S15)', scale=0.1, unit='°C'),
    R(160, T.I16, 'Temperatura T16', scale=0.1, unit='°C'),
    R(162, T.I16, 'Status temperatury T1 w zasobniku CWU', kind=K.ENUM, options=SENSOR_STATUS),
    R(164, T.I16, 'Status temperatury T2 w buforze CO', kind=K.ENUM, options=SENSOR_STATUS),
    R(166, T.I16, 'Status temperatury T3 wlotu do skraplaczy', kind=K.ENUM, options=SENSOR_STATUS),
    R(168, T.I16, 'Status temperatury T4 pierwszego skraplacza', kind=K.ENUM, options=SENSOR_STATUS),
    R(170, T.I16, 'Status temperatury T5 drugiego skraplacza', kind=K.ENUM, options=SENSOR_STATUS),
    R(172, T.I16, 'Status temperatury T6 wylotu wody za skraplaczem', kind=K.ENUM, options=SENSOR_STATUS),
    R(174, T.I16, 'Status temperatury T7 wlotu wody CWU do skraplacza', kind=K.ENUM, options=SENSOR_STATUS),
    R(176, T.I16, 'Status temperatury T8 skraplacza CWU', kind=K.ENUM, options=SENSOR_STATUS),
    R(178, T.I16, 'Status temperatury T9 powrotu cyrkulacji', kind=K.ENUM, options=SENSOR_STATUS),
    R(180, T.I16, 'Status temperatury T10', kind=K.ENUM, options=SENSOR_STATUS),
    R(182, T.I16, 'Status temperatury T11 za mieszaczem obiegu CO1', kind=K.ENUM, options=SENSOR_STATUS),
    R(184, T.I16, 'Status temperatury T12 w pokoju', kind=K.ENUM, options=SENSOR_STATUS),
    R(186, T.I16, 'Status temperatury T13 obiegu CO2', kind=K.ENUM, options=SENSOR_STATUS),
    R(188, T.I16, 'Status temperatury T14 na zewnatrz', kind=K.ENUM, options=SENSOR_STATUS),
    R(190, T.I16, 'Status temperatury T15 wylotu wody za skraplaczem CWU', kind=K.ENUM, options=SENSOR_STATUS),
    R(192, T.I16, 'Status temperatury T16', kind=K.ENUM, options=SENSOR_STATUS),
    R(194, T.I16, 'Stan wejsc cyfrowych modulu MG426'),
    R(196, T.U32, 'Stan algorytmu', kind=K.BITS, bits=('grzanie CO', 'grzanie CWU', 'Niska temp. dla CO', 'Niska temp. dla CWU', 'pompa ciepła wyłączona', '[C01] Ochrona skraplacza przed zamarznięciem w trybie chłodzenia - poziom 1', '[C01] Ochrona skraplacza przed zamarznięciem w trybie chłodzenia - poziom 2', '[C02] Blokada chłodzenia', 'za wysoka temperatura na wyjsciu', 'za niska temperatura na wyjsciu', 'Brak przepływu', 'Ochrona PC - zbyt niska temperatura wody', 'Wysoka taryfa', 'Wysoka taryfa - zmienna pomocnicza')),
    R(200, T.U8, 'Bieg sprężarki (0-10)'),
    R(201, T.U8, 'Bieg sprężarki PC2 (0-10)'),
    R(202, T.U8, 'Bieg sprężarki PC3 (0-10)'),
    R(203, T.U8, 'Bieg sprężarki PC4 (0-10)'),
    R(204, T.U8, 'Bieg sprężarki PC5 (0-10)'),
    R(205, T.U8, 'Bieg sprężarki PC6 (0-10)'),
    R(206, T.U8, 'Bieg sprężarki PC7 (0-10)'),
    R(207, T.U8, 'Bieg sprężarki PC8 (0-10)'),
    R(208, T.U32, 'Stan wyjsc w module MG426', kind=K.BITS, bits=('P1 - pompa skraplacza (RL01)', 'pompa obiegowa P2 skraplacza RL02', 'P3 - pompa skraplacza (RL03)', 'Zawór ZT2: CWU', 'pompa cyrkulacyjna CWU', 'pompa obiegu CO1', 'zawór mieszający - otwieranie (RL07)', 'zawór mieszający - zamykanie (RL08)', 'pompa obiegu CO2', 'Zawór ZT2: chłodzenie', 'pompa obiegu CO3', 'włączenie grzałki dla CWU', 'włączenie grzałki dla CO')),
    R(212, T.I16, 'bieg pompy skraplacza'),
    R(214, T.I16, 'Stopien wysterowania pompy obiegowej P2 skraplacza'),
    R(300, T.I16, 'PC1 - temp. powietrza na wlocie do pompy ciepła - Ta', scale=0.1, unit='°C'),
    R(302, T.I16, 'PC1 - temp. czynnika w parowniku - Tp', scale=0.1, unit='°C'),
    R(304, T.I16, 'PC1 - temp. czynnika za sprężarką - Td', scale=0.1, unit='°C'),
    R(306, T.I16, 'PC1 - temp. czynnika przed sprężarką - Ts', scale=0.1, unit='°C'),
    R(308, T.I16, 'PC1 - ambient temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(310, T.I16, 'PC1 - evaporator coil temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(312, T.I16, 'PC1 - gas discharge temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(314, T.I16, 'PC1 - gas return temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(316, T.I16, 'PC1 - stopień otwarcia zaworu rozprężnego EV1'),
    R(318, T.I16, 'PC1 - natężenie prądu', scale=0.1, unit='A'),
    R(320, T.I16, 'PC1 - napięcie zasilania', unit='V'),
    R(322, T.I16, 'PC1 - częstotliwość pracy sprężarki', unit='Hz'),
    R(324, T.I16, 'PC1 - evaporator pressure status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(326, T.I16, 'PC1 - ciśnienie czynnika w parowniku - LP', scale=0.1, unit='bar'),
    R(328, T.I16, 'PC1 - condenser pressure status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(330, T.I16, 'PC1 - ciśnienie czynnika w skraplaczu - HP', scale=0.1, unit='bar'),
    R(332, T.I16, 'PC1 - rozmrażanie', kind=K.ENUM, options={0: 'niaktywne', 1: 'aktywne'}),
    R(334, T.I16, 'PC1 - relay control feedback', kind=K.BITS, bits=('HP switch (switch feedback) /stary protokół komunikacyjny/ [PC1]', 'LP switch (switch feedback) /stary protokół komunikacyjny/ [PC1]', 'Grzałka tacy kondensatu [PC1]', 'Grzałka karteru sprężarki (nowy protokół komunikacyjny) [PC1]', 'Grzałka karteru sprężarki (stary protokół)/ Zawór 4-drogowy (nowy protokół) [PC1]', 'AC fan low speed', 'W2 - wysoki bieg wentylatora', '4-way valve')),
    R(336, T.I16, 'PC1 - Failure protection 1', kind=K.BITS, bits=('[P01] Zabezpieczenie głównego zasilania - PC1', '[P02] Zabezpieczenie zasilania sprężarki', '[P03] Zabezpieczenie modułu IPM - PC1', '[P04] Zabezpieczenie przed tworzeniem korków oleju - PC1', '[P05] Zabezpieczenie niewłaściwego ciśnienia w układzie chłodniczym - PC1', '[P06] Wysokie ciśnienie w układzie chłodniczym - PC1', '[P07] Wstępne podgrzanie oleju w sprężarce - PC1', '[P08] Zbyt wysoka temperatura tłoczenia - PC1', '[P09] Zabezpieczenie temperatury parownika', '[P10] Napięcie AC poza dopuszczalnym zakresem', '[P11] Temperatura zewnętrzna poza skalą dopuszczalną do pracy urządzenia - PC1', '[P12] Zabezpieczenie prędkości pracy sprężarki w zależności od zbyt wysokiej/niskiej temperatury zewnętrznej - PC1', '[P13] Rozwarty styk CN - PC1')),
    R(338, T.I16, 'PC1 - Failure protection 2', kind=K.BITS, bits=('[F01] Błąd czujnika temperatury wlotu powietrza Ta - PC1', '[F02] Błąd czujnika temperatury parownika Tp - PC1', '[P08] Zbyt wysoka temperatura tłoczenia', '[F04] Błąd czujnika temperatury na ssaniu Ts', '[F05] Błąd czujnika ciśnienia parowania - PC1', '[F06] Błąd czujnika ciśnienia skraplania', '[F07] Rozwarcie presostatu wysokiego ciśnienia - PC1', '[F07] Rozwarcie presostatu niskiego ciśenienia - PC1', '[F08] Błąd zasilania wentylatora A - PC1', '[F09] Błąd zasilania wentylatora B - PC1', '[F10] Błąd ciśnienia parowania', '[F11] Błąd ciśnienia skraplania - PC1')),
    R(340, T.I16, 'PC1 - Failure protection 3', kind=K.BITS, bits=('[E01] Błąd komunikacji pomiędzy jednostkami pompy ciepła - PC2', '[E02] Błąd komunikacji w jednostce zewnętrznej - PC1', '[E03] Błąd zasilania sprężarki (zwarcie/przerwany obwód)', '[E04] Błąd zasilania sprężarki (przeciążenie)', '[E05] Błąd modułu IPM/ sterownika sprężarki - PC1', '[E06] Napięcie prądu DC poza zakresem pracy - PC1', '[E07] Błąd natężenia prądu AC - PC1', '[E08] Błąd pamięci EEPROM')),
    R(342, T.I16, 'PC1 - rezerwa'),
    R(350, T.I16, 'PC2 - temp. powietrza na wlocie do pompy ciepła - Ta', scale=0.1, unit='°C'),
    R(352, T.I16, 'PC2 - temp. czynnika w parowniku - Tp', scale=0.1, unit='°C'),
    R(354, T.I16, 'PC2 - temp. czynnika za sprężarką - Td', scale=0.1, unit='°C'),
    R(356, T.I16, 'PC2 - temp. czynnika przed sprężarką - Ts', scale=0.1, unit='°C'),
    R(358, T.I16, 'PC2 - ambient temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(360, T.I16, 'PC2 - evaporator coil temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(362, T.I16, 'PC2 - gas discharge temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(364, T.I16, 'PC2 - gas return temperature status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(366, T.I16, 'PC2 - stopień otwarcia zaworu rozprężnego EV2'),
    R(368, T.I16, 'PC2 - natężenie prądu', scale=0.1, unit='A'),
    R(370, T.I16, 'PC2 - napięcie zasilania', unit='V'),
    R(372, T.I16, 'PC2 - częstotliwość pracy sprężarki', unit='Hz'),
    R(374, T.I16, 'PC2 - evaporator pressure status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(376, T.I16, 'PC2 - ciśnienie czynnika w parowniku - LP', scale=0.1, unit='bar'),
    R(378, T.I16, 'PC2 - condenser pressure status', kind=K.ENUM, options=HP_SENSOR_STATUS),
    R(380, T.I16, 'PC2 - ciśnienie czynnika w skraplaczu - HP', scale=0.1, unit='bar'),
    R(382, T.I16, 'PC2 - rozmrażanie', kind=K.ENUM, options={0: 'nieaktywne', 1: 'aktywne'}),
    R(384, T.I16, 'PC2 - relay control feedback', kind=K.BITS, bits=('HP switch (switch feedback) /stary protokół komunikacyjny/ [PC2]', 'LP switch (switch feedback)', 'Grzałka tacy kondensatu [PC2]', 'Compressor pre-heat', 'Grzałka karteru sprężarki [PC2]', 'AC fan low speed', 'AC fan high speed', '4-way valve')),
    R(386, T.I16, 'PC2 - Failure protection 1', kind=K.BITS, bits=('[P01] Zabezpieczenie głównego zasilania - PC2', '[P02] Zabezpieczenie zasilania sprężarki - PC2', '[P03] Zabezpieczenie modułu IPM - PC2', '[P04] Zabezpieczenie przed tworzeniem korków oleju - PC2', '[P05] Zabezpieczenie niewłaściwego ciśnienia w układzie chłodniczym - PC2', '[P06] Wysokie ciśnienie w układzie chłodniczym - PC2', '1st start pre-heat protection', '[P08] Zbyt wysoka temperatura tłoczenia - PC2', 'Outdoor evaporator coil temp. sensor protection', 'AC over high/low voltage protection', 'Compressor Protection By Amb Temp', 'Frequency Limit By Amb Temp E12', 'Low pressure switch bridge')),
    R(388, T.I16, 'PC2 - Failure protection 2', kind=K.BITS, bits=('[F01] Błąd czujnika temperatury wlotu powietrza Ta - PC2', 'Outdoor evaporator coil temp. sensor failure', '[F03] Błąd czujnika temperatury na tłoczeniu Td', '[F04] Błąd czujnika temperatury na ssaniu Ts', '[F05] Błąd czujnika ciśnienia parowania - PC2', '[F06] Błąd czujnika ciśnienia skraplania', '[F07] Rozwarcie presostatu wysokiego ciśnienia', 'Low pressure side pressure failure', '[F08] Błąd zasilania wentylatora A - PC2', 'DC fan B failure', 'Evaporator pressure failure', 'Condenser pressure failure', 'Flow Switch Protection In Cooling/Defrosting Mode')),
    R(390, T.I16, 'PC2 - Failure protection 3', kind=K.BITS, bits=('Master and slave communication failure', '[E02] Błąd komunikacji w jednostce zewnętrznej', 'Compressor phase current failure (open/short circuit)', 'Compressor phase current overload (over current)', 'Compressor driver failure', '[E06] Napięcie prądu DC poza zakresem pracy - PC2', '[E07] Błąd natężenia prądu AC - PC2', '[E08] Błąd pamięci EEPROM')),
    R(392, T.I16, 'PC2 - rezerwa'),
    R(399, T.U8, 'PC2 - Delta Regulacji Kompresora', scale=0.1),
    R(400, T.U8, 'ustawiony bieg pompy skraplacza dla CO - auto', writable=True),
    R(401, T.U8, 'ustawiony bieg pompy skraplacza dla CWU - auto', writable=True),
    R(402, T.U8, 'ustawiony zakres ochrona parownika - auto [°C]'),
    # x0.1 °C: raw 50 while the portal showed 5 (2026-12-26) / surowo 50, portal pokazał 5
    R(403, T.U8, 'ustawiony zakres regulacji sprężarki dla CO - auto [°C]', scale=0.1, unit='°C'),
    R(404, T.I16, 'Flaga blokady auto CO'),
    R(406, T.I16, 'Srednia auto CO'),
    R(408, T.I16, 'temp. ustawiona dla CWU', scale=0.1, unit='°C'),
    R(410, T.I16, 'temp. wody grzewczej ustawiona dla CO1', scale=0.1, unit='°C'),
    R(412, T.I16, 'temp. wody grzewczej ustawiona dla CO2', scale=0.1, unit='°C'),
    R(414, T.U32, 'Alarmy MG426 1', kind=K.BITS, bits=('[G01] Błąd komunikacji elektroniki jednostki wewnętrznej pompy ciepła', 'Blad Wersji G923', '[G03] Błąd komunikacji pomiędzy jednostkami pompy ciepła - PC1', '[G04] Błąd komunikacji pomiędzy jednostkami pompy ciepła - PC2', 'HP3 blad komunikacji', 'HP4 blad komunikacji', 'HP5 blad komunikacji', 'HP6 blad komunikacji', 'HP7 blad komunikacji', 'HP8 blad komunikacji', 'zgłoszony bląd od pomy HP1', 'zgłoszony bląd od pomy HP2', 'zgłoszony bląd od pomy HP3', 'zgłoszony bląd od pomy HP4', 'zgłoszony bląd od pomy HP5', 'zgłoszony bląd od pomy HP6', 'zgłoszony bląd od pomy HP7', 'zgłoszony bląd od pomy HP8')),
    R(418, T.U32, 'Alarmy MG426 2', kind=K.BITS, bits=('[S01] Błąd czujnika temperatury CWU (T1)', '[S02] Błąd czujnika temperatury bufora CO (T2)', '[S03] Błąd czujnika temperatury wody na wlocie do skraplacza (T3)', '[S04] Błąd czujnika temperatury czynnika w skraplaczu PC1 (T4)', '[S05] Błąd czujnika temperatury czynnika w skraplaczu PC2 (T5)', '[S06] Błąd czujnika temperatury wody na wylocie ze skraplacza (T6)', '[S07] Błąd czujnika temperatury powrotu obiegu CO1 (T7)', '[S09] Błąd czujnika temperatury powrotu cyrkulacji (T9)', '[S11] Błąd czujnika temperatury za mieszaczem CO (T11)', 'bootloader', '[S11] Błąd czujnika temperatury za mieszaczem CO (T11)', '[S12] Błąd czujnika temperatury pokojowej obiegu CO1 (T12)', '[S13] Błąd czujnika temperatury pokojowej obiegu CO2 (T13)', 'Błąd czujnika temperatury zewnętrznej (T14)', 'Brak przepływu', 'T16Failure')),
    R(422, T.U32, 'Alarmy MG426 3', kind=K.BITS, bits=('[C01] Ochrona skraplacza przed zamarznięciem w trybie chłodzenia - poziom 2', '[C02] Blokada chłodzenia', 'OutletOverheating', '[S15] Brak przepływu', 'NiskaTempWodyT3')),
    R(426, T.U32, 'Alarmy MG426 4'),
    R(430, T.U8, 'Tryb goście (stan)'),
    R(431, T.U8, 'Antylegionella'),
    R(432, T.U8, 'Współpraca z PV (status pracy)'),
    R(433, T.U8, 'Magazyn ciepła'),
    R(434, T.U8, 'Rozmrażanie'),
    R(435, T.U8, 'g426p02 rejestr 435'),
    R(436, T.U8, 'Rozmrażanie - warunek (bitowo)'),
    R(437, T.U8, 'g426p02 rejestr 437'),
    R(438, T.U8, 'g426p02 rejestr 438'),
    R(439, T.U8, 'g426p02 rejestr 439'),
    R(440, T.U8, 'g426p02 rejestr 440'),
    R(441, T.U8, 'g426p02 rejestr 441'),
    R(442, T.U8, 'g426p02 rejestr 442'),
    R(443, T.U8, 'g426p02 rejestr 443'),
    R(444, T.U8, 'g426p02 rejestr 444'),
    R(445, T.U8, 'g426p02 rejestr 445'),
    R(446, T.U8, 'g426p02 rejestr 446'),
    R(447, T.U8, 'g426p02 rejestr 447'),
    R(448, T.U8, 'Wersja programu'),
    R(449, T.U8, 'Błąd czujnika T14'),
    R(450, T.I16, 'T6-T3 aktualne'),
    R(452, T.I16, 'T6-T3 max aktualnego cyklu'),
    R(454, T.I16, 'g426p02 rejestr 454'),
    R(456, T.I16, 'SG Ready (status pracy)'),
    R(458, T.I16, 'żądanie grzania CWU'),
    R(460, T.I16, 'wyliczony bieg kompresora'),
    R(462, T.I16, 'rozmrażanie - manualne włączenie'),
    R(464, T.I16, 'Tryb goście'),
    R(466, T.I16, 'temp. wody grzewczej - żądanie dla sprężarki', scale=0.1, unit='°C'),
    R(468, T.I16, 'temp. wody grzewczej ustawiona dla CO3', scale=0.1, unit='°C'),
    R(470, T.I16, 'Tryb cichy (stan)'),  # raw value as read; maybe a bit field / surowa wartość; może pole bitowe
    R(472, T.I16, 'zapis trybu pracy PC zapis rej.4000: 0-st. 1-chł. 2-grz. 4-rozm. 0xFFFF'),
    R(474, T.I16, 'g426p02 rejestr 474'),
    R(476, T.I16, 'odczyt trybu pracy PC zapis rej.2100: 0-st. 1-chł. 2-grz. 4-rozm. 0xFFFF'),
    R(478, T.I16, 'g426p02 rejestr 478'),
    R(480, T.I16, 'g426p02 rejestr 480'),
    R(482, T.I16, 'Wersja oprogramowania [dzień, miesiąc]'),
    R(484, T.I16, 'Wersja oprogramowania jednostki zewnętrznej [PC1]'),
    R(486, T.I16, 'Wersja oprogramowania jednostki zewnętrznej [PC2]'),
    R(488, T.I16, 'Rozmrażanie - warunek'),
    R(998, T.I16, 'Status zapisu', kind=K.ENUM, options={0: 'zapis daty i czasu w toku', 1: 'błąd zapisu daty i czasu', 2: 'zapis parametrów w toku', 3: 'błąd zapisu parametrów'}),
    R(1000, T.I16, 'Włączenie pompy ciepła', kind=K.ENUM, options=NO_YES, writable=True),
    R(1002, T.I16, 'Konfiguracja pompy ciepła z instalacją', kind=K.ENUM, options={0: 'konfiguracja 1', 1: 'konfiguracja 2', 2: 'konfiguracja 3', 3: 'konfiguracja 4', 4: 'konfiguracja 5', 5: 'konfiguracja 6', 6: 'konfiguracja 7', 7: 'konfiguracja 8', 8: 'konfiguracja 9'}, writable=True),
    R(1004, T.I16, 'Tryb pracy pompy ciepła (do 2r)', kind=K.ENUM, options={0: 'CWU', 1: 'CO', 2: 'CWU CO'}, writable=True),
    R(1006, T.I16, 'Sprężarka - zwłoka do obniżenia biegu dla CO', unit='s', writable=True),
    R(1008, T.I16, 'Opóźnienie dołączenia drugiej sprężarki (PCCO 20)', unit='min', writable=True),
    R(1010, T.I16, 'Ochrona par. - zwłoka do podniesienia delty z rej. 1336 o 0,1st.C', unit='min', writable=True),
    R(1012, T.I16, 'Histereza załączenia CWU', scale=0.1, unit='°C', writable=True),
    R(1014, T.I16, 'Sprężarka - delta regulacji biegów dla CWU', scale=0.1, unit='°C', writable=True),
    R(1016, T.I16, 'Rozmrażanie - tr czas różnicy (T14-Tp )> Trt (warunek 7)', writable=True),
    R(1018, T.I16, 'Rozmrażanie -Tr różnica (T14 – Tp) dla T14 = 10˚C (warunek 6)', scale=0.1, unit='°C', writable=True),
    R(1020, T.I16, 'Temperatura zewnętrzna wyłączenia grzania CWU', scale=0.1, unit='°C', writable=True),
    R(1022, T.I16, 'Histereza załączenia CO', scale=0.1, unit='°C', writable=True),
    R(1024, T.I16, 'Rozmrażanie - spadek COP (warunek 5)', unit='%', writable=True),
    R(1026, T.I16, 'Sprężarka - dodatek temp. powyżej żądania dla regulacji biegów dla CO', scale=0.1, unit='°C', writable=True),
    R(1028, T.I16, 'Korekta czujnika temp. zew. T14', scale=0.1, unit='°C', writable=True),
    R(1030, T.I16, 'Tryb pracy instalacji CO', kind=K.ENUM, options={0: 'grzanie', 1: 'chlodzenie'}, writable=True),
    R(1032, T.I16, 'Temperatura zewnętrzna wyłączenia grzania CO', scale=0.1, unit='°C', writable=True),
    R(1034, T.I16, 'Pompa skraplacza - delta podniesienia biegu dla CO', scale=0.1, unit='°C', writable=True),
    R(1036, T.I16, 'Pompa skraplacza - minimalne obroty', unit='rpm', writable=True),
    R(1038, T.I16, 'Pompa skraplacza - maksymalne obroty', unit='rpm', writable=True),
    R(1040, T.I16, 'Pompa skraplacza - delta podniesienia biegu dla CWU', scale=0.1, unit='°C', writable=True),
    R(1042, T.I16, 'Pompa skraplacza - opóźnienie podniesienia biegu', unit='s', writable=True),
    R(1044, T.I16, 'Typ pompy ciepła', writable=True),
    R(1046, T.I16, 'Rozmrażanie - manualne włączenie', kind=K.ENUM, options={0: 'nieaktywne', 1: 'aktywne'}, writable=True),
    R(1048, T.I16, 'Rozmrażanie - Trt różnica (T14-Tp) (warunek 7)', scale=0.1, unit='°C', writable=True),
    R(1050, T.I16, 'Typ pompy ciepła (do 2r)', kind=K.ENUM, options={0: '10kW', 1: '13kW', 2: 'GEO'}, writable=True),
    R(1052, T.I16, 'Konfiguracja grzałek CO i CWU', kind=K.ENUM, options=NO_YES, writable=True),
    R(1054, T.I16, 'Sprężarka - zwłoka do podniesienia biegu dla CO', unit='s', writable=True),
    R(1056, T.I16, 'Sprężarka - ustawienie biegu', writable=True),
    R(1058, T.I16, 'Rozmrażanie – algorytm z sterownika G426', kind=K.ENUM, options=NO_YES, writable=True),
    R(1060, T.I16, 'histereza zalaczenia hp dla chlodzenia', scale=0.1, unit='°C', writable=True),
    R(1062, T.I16, 'Pompa skraplacza - temperatura załączenia - ochrona monoblok', scale=0.1, unit='°C', writable=True),
    R(1064, T.I16, 'Czas blokady po zmniejszeniu prędkości kompresora dla Cwu', writable=True),
    R(1066, T.I16, 'Czas blokady po zwiększeniu prędkości kompresora dla Cwu', writable=True),
    R(1068, T.I16, 'Minimalny bieg pompy skraplacza P1', writable=True),
    R(1070, T.I16, 'Temperatura zadana dla CWU tryb komfort', scale=0.1, unit='°C', writable=True),
    R(1072, T.I16, 'Temperatura zadana dla CWU tryb ekonomiczny', scale=0.1, unit='°C', writable=True),
    R(1074, T.I16, 'Włączenie pompy cyrkulacyjnej', kind=K.ENUM, options=NO_YES, writable=True),
    R(1076, T.I16, 'Minimalna temperatura uruchomienia pompy cyrkulacyjnej', scale=0.1, unit='°C', writable=True),
    R(1078, T.I16, 'Tryb pracy pompy cyrkulacyjnej', kind=K.ENUM, options={0: 'ciagly', 1: 'Przerywany', 2: 'komfort'}, writable=True),
    R(1080, T.I16, 'Czas pracy pompy cyrkulacyjnej w trybie przerywanym', unit='min', writable=True),
    R(1082, T.I16, 'Czas postoju pompy cyrkulacyjnej w trybie przerywanym', unit='min', writable=True),
    R(1084, T.U32, 'Program czasowy dla obwodu CWU wlacz wylacz Pn-Pt', kind=K.SCHEDULE, writable=True),
    R(1088, T.U32, 'Program czasowy dla obwodu CWU wlacz wylacz So', kind=K.SCHEDULE, writable=True),
    R(1092, T.U32, 'Program czasowy dla obwodu CWU wlacz wylacz Nd', kind=K.SCHEDULE, writable=True),
    R(1096, T.U32, 'Program czasowy dla obwodu CWU ekonomiczny komfort Pn Pt', kind=K.SCHEDULE, writable=True),
    R(1100, T.U32, 'Program czasowy dla obwodu CWU ekonomiczny komfort So', kind=K.SCHEDULE, writable=True),
    R(1104, T.U32, 'Program czasowy dla obwodu CWU ekonomiczny komfort Nd', kind=K.SCHEDULE, writable=True),
    R(1108, T.I16, 'Antylegionella termin 1 status', kind=K.ENUM, options=NO_YES, writable=True),
    R(1110, T.I16, 'Antylegionella termin 1 dzien rozpoczecia', writable=True),
    R(1112, T.I16, 'Antylegionella termin 1 godzina rozpoczecia', writable=True),
    R(1114, T.I16, 'Antylegionella termin 2 status', kind=K.ENUM, options=NO_YES, writable=True),
    R(1116, T.I16, 'Antylegionella termin 2 dzien rozpoczecia', writable=True),
    R(1118, T.I16, 'Antylegionella termin 2 godzina rozpoczecia', writable=True),
    R(1120, T.I16, 'wyłączenie pomp CO w czasie grzania CWU', kind=K.ENUM, options=NO_YES, writable=True),
    R(1122, T.I16, 'pomiar temperatury pokojowej CO2', kind=K.ENUM, options={0: 'czujnik temp. (NTC5K)', 1: 'termostat – roz. grzanie, zw.chło.', 2: 'termostat – zw. grzanie, roz.chło.', 3: 'termostat roz. grzanie/chłodzenie', 4: 'termostat zw. grzanie/chłodzenie'}, writable=True),
    R(1124, T.I16, 'pomiar temperatury pokojowej CO3', kind=K.ENUM, options={0: 'czujnik temp. (NTC5K)', 1: 'termostat – roz. grzanie, zw.chło.', 2: 'termostat – zw. grzanie, roz.chło.', 3: 'termostat roz. grzanie/chłodzenie', 4: 'termostat zw. grzanie/chłodzenie'}, writable=True),
    R(1126, T.I16, 'kalibracja czujnika temperatury zewnętrznej T8', scale=0.1, unit='°C', writable=True),
    R(1128, T.I16, 'kalibracja czujnika temperatury zewnętrznej T12', scale=0.1, unit='°C', writable=True),
    R(1130, T.I16, 'kalibracja czujnika temperatury zewnętrznej T13', scale=0.1, unit='°C', writable=True),
    R(1132, T.I16, 'Wybór czujnika temp zewnetrznej', kind=K.ENUM, options={0: 'czujnik T14', 1: 'czujnik Ta'}, writable=True),
    R(1134, T.I16, 'Tryb cichy (Program czasowy)', writable=True),
    R(1136, T.U32, 'Tryb cichy - program czasowy', kind=K.SCHEDULE, writable=True),
    R(1140, T.I16, 'Magazyn PV', writable=True),
    R(1142, T.I16, 'Magazyn SG Ready', writable=True),
    R(1144, T.I16, 'Szybkie przełączanie CO-CWU', writable=True),
    R(1146, T.I16, 'Wolny P1146', writable=True),
    R(1148, T.I16, 'Wolny P1148', writable=True),
    R(1150, T.I16, 'Bieg startu kompresora dla CWU', writable=True),
    R(1152, T.I16, 'Bieg startu kompresora dla CO', writable=True),
    R(1154, T.I16, 'Rozmrażanie - czas spadku COP do uruchomienia rozmrażania oraz ilość pomiarów co 1 s do wyliczenia średniej COP', unit='s', writable=True),
    R(1156, T.I16, 'Włączenie pracy obiegu CO3', writable=True),
    R(1158, T.I16, 'Bufor EKO', writable=True),
    R(1160, T.I16, 'Włączenie grzania CWU', kind=K.ENUM, options=NO_YES, writable=True),
    # Values as in the user's old YAML (2026-12-13) / wartości jak w starym YAML użytkownika
    R(1162, T.I16, 'Zawór mieszający (konfiguracja)', kind=K.ENUM, options={0: 'brak', 1: 'CO', 2: 'inst. CO'}, writable=True),
    R(1164, T.I16, 'Współpraca z PV (konfiguracja)', writable=True),
    R(1166, T.I16, 'Korekta temperatury wody grzewczej w trybie komfort', scale=0.1, unit='°C', writable=True),
    R(1168, T.I16, 'Bieg Pompy Obiegowej Skraplacza 1', writable=True),
    R(1170, T.I16, 'Sposob sterowania instalacja CO', kind=K.ENUM, options={0: 'manualne', 1: 'według wybranej krzywej grzania'}, writable=True),
    R(1172, T.I16, 'Włączenie pracy obiegu CO1', kind=K.ENUM, options=NO_YES, writable=True),
    R(1174, T.I16, 'Program czasowy 15 min', kind=K.ENUM, options=NO_YES, writable=True),
    R(1176, T.I16, 'Wymagana temperatura pokojowa CO1 - komfort', scale=0.1, unit='°C', writable=True),
    R(1178, T.I16, 'Wymagana temperatura pokojowa CO1 - eko', scale=0.1, unit='°C', writable=True),
    R(1180, T.I16, 'Wymagana temperatura pokojowa dla chlodzenia CO1 w trybie komfort', scale=0.1, unit='°C', writable=True),
    R(1182, T.I16, 'Wymagana temperatura pokojowa dla chlodzenia CO1 w trybie ekonomicznym', scale=0.1, unit='°C', writable=True),
    R(1184, T.I16, 'Histereza dla wymaganej temperatury pokojowej', scale=0.1, unit='°C', writable=True),
    R(1186, T.I16, 'Temperatura zadana dla obwodu grzewczego CO1 w trybie komfort', scale=0.1, unit='°C', writable=True),
    R(1188, T.I16, 'Temperatura zadana dla obwodu grzewczego CO1 w trybie ekonomicznym', scale=0.1, unit='°C', writable=True),
    R(1190, T.I16, 'Dodatek dla bufora CO do temperatury obwodu grzewczego CO1', scale=0.1, unit='°C', writable=True),
    R(1192, T.I16, 'Numer krzywej grzania dla obwodu grzewczego CO1', writable=True),
    R(1194, T.I16, 'Czas pracy zaworu mieszajacego', unit='s', writable=True),
    R(1196, T.I16, 'Czas postoju zaworu mieszającego', unit='s', writable=True),
    R(1198, T.U32, 'Program czasowy dla obwodu CO1 wlacz wylacz Pn Pt', kind=K.SCHEDULE, writable=True),
    R(1202, T.U32, 'Program czasowy dla obwodu CO1 wlacz wylacz So', kind=K.SCHEDULE, writable=True),
    R(1206, T.U32, 'Program czasowy dla obwodu CO1 wlacz wylacz Nd', kind=K.SCHEDULE, writable=True),
    R(1210, T.U32, 'Program czasowy dla obwodu CO1 ekonomiczny komfort Pn Pt', kind=K.SCHEDULE, writable=True),
    R(1214, T.U32, 'Program czasowy dla obwodu CO1 ekonomiczny komfort So', kind=K.SCHEDULE, writable=True),
    R(1218, T.U32, 'Program czasowy dla obwodu CO1 ekonomiczny komfort Nd', kind=K.SCHEDULE, writable=True),
    R(1222, T.I16, 'Korekta krzywej obwodu CO1', scale=0.1, unit='°C', writable=True),
    R(1224, T.I16, 'Tryb pracy pompy obiegowej CO1', writable=True),
    R(1226, T.I16, 'Czas pracy w trybie komfortu 2 obwodu CO1', unit='min', writable=True),
    R(1228, T.I16, 'Czas postoju w trybie komfortu 2 obwodu CO1', unit='min', writable=True),
    R(1230, T.I16, 'Min. Temp. powrotu w komforcie 3 obwodu CO1', scale=0.1, unit='°C', writable=True),
    R(1232, T.I16, 'Temperatura Zasilania w trybie komfortu 3', scale=0.1, unit='°C', writable=True),
    R(1234, T.I16, 'Min. Temp. zasilania od krzywej obwodu CO1', scale=0.1, unit='°C', writable=True),
    R(1236, T.I16, 'Max. Temp. zasilania od krzywej obwodu CO1', scale=0.1, unit='°C', writable=True),
    R(1238, T.I16, 'Praca pompy P6 podczas chłodzenia', kind=K.ENUM, options=NO_YES, writable=True),
    R(1240, T.I16, 'Temperatura wody lodowej w chlodzeniu', scale=0.1, unit='°C', writable=True),
    R(1242, T.I16, 'Czas dla zmiany delty regulacji sprężarki', writable=True),
    R(1244, T.I16, 'Naddatek temp. dla zmiany delty reg. sprężarki', scale=0.1, unit='°C', writable=True),
    R(1246, T.U32, 'Program czasowy magazynu ciepła - Pn-Pt', kind=K.SCHEDULE, writable=True),
    R(1250, T.U32, 'Program czasowy magazynu ciepła - So', kind=K.SCHEDULE, writable=True),
    R(1254, T.U32, 'Program czasowy magazynu ciepła - Nd', kind=K.SCHEDULE, writable=True),
    R(1258, T.I16, 'Żądana temperatura wody dla magazynu CO - bufor z T2', scale=0.1, unit='°C', writable=True),
    R(1260, T.I16, 'Czas pracy grzałki podczas grzania magazynu wody – czas liczony od końca przedziału pracy.', unit='min', writable=True),
    R(1262, T.I16, 'Max. bieg sprężarki dla PV / magazynu ciepła', writable=True),
    R(1264, T.I16, 'rejestr 1264 (znaczenie nieznane)', scale=0.1, unit='°C', writable=True),
    R(1266, T.I16, 'Wymagana temperatura pokojowa CO2 - eko (chłodzenie)', scale=0.1, unit='°C', writable=True),
    R(1268, T.I16, 'Wymagana temperatura pokojowa CO3 - eko (chłodzenie)', scale=0.1, unit='°C', writable=True),
    R(1270, T.I16, 'Włączenie pracy obiegu CO2', kind=K.ENUM, options=NO_YES, writable=True),
    R(1272, T.I16, 'Koperta pracy - punkt D, T6', scale=0.1, unit='°C', writable=True),
    R(1274, T.I16, 'Wymagana temperatura pokojowa CO2 - komfort', scale=0.1, unit='°C', writable=True),
    R(1276, T.I16, 'Wymagana temperatura pokojowa CO2 - eko', scale=0.1, unit='°C', writable=True),
    R(1278, T.I16, 'Histereza dla wymaganej temperatury obiektu', scale=0.1, unit='°C', writable=True),
    R(1280, T.I16, 'Temperatura zadana dla obwodu grzewczego CO2 w trybie komfort', scale=0.1, unit='°C', writable=True),
    R(1282, T.I16, 'Temperatura zadana dla obwodu grzewczego CO2 w trybie ekonomicznym', scale=0.1, unit='°C', writable=True),
    R(1284, T.I16, 'Dodatek dla bufora CO do temperatury obwodu grzewczego CO2', scale=0.1, unit='°C', writable=True),
    R(1286, T.I16, 'Numer krzywej grzania dla obwodu grzewczego CO2', writable=True),
    R(1288, T.U32, 'Program czasowy dla obwodu CO2 wlacz wylacz Pn Pt', kind=K.SCHEDULE, writable=True),
    R(1292, T.U32, 'Program czasowy dla obwodu CO2 wlacz wylacz So', kind=K.SCHEDULE, writable=True),
    R(1296, T.U32, 'Program czasowy dla obwodu CO2 wlacz wylacz Nd', kind=K.SCHEDULE, writable=True),
    R(1300, T.U32, 'Program czasowy dla obwodu CO2 ekonomiczny komfort Pn Pt', kind=K.SCHEDULE, writable=True),
    R(1304, T.U32, 'Program czasowy dla obwodu CO2 ekonomiczny komfort So', kind=K.SCHEDULE, writable=True),
    R(1308, T.U32, 'Program czasowy dla obwodu CO2 ekonomiczny komfort Nd', kind=K.SCHEDULE, writable=True),
    R(1312, T.I16, 'Korekta krzywej obwodu CO2', scale=0.1, unit='°C', writable=True),
    R(1314, T.I16, 'Tryb pracy pompy obiegowej CO2', writable=True),
    R(1316, T.I16, 'Czas pracy w trybie komfortu 2 obwodu CO2', unit='min', writable=True),
    R(1318, T.I16, 'Czas postoju w trybie komfortu 2 obwodu CO2', unit='min', writable=True),
    R(1320, T.I16, 'Min. Temp. powrotu w komforcie 3 obwodu CO2', scale=0.1, unit='°C', writable=True),
    R(1322, T.I16, 'Min. temp. zasilania od krzywej obwodu CO2', scale=0.1, unit='°C', writable=True),
    R(1324, T.I16, 'Max. temp. zasilania od krzywej obwodu CO2', scale=0.1, unit='°C', writable=True),
    R(1326, T.I16, 'Obieg CO2 (konfiguracja)', writable=True),
    R(1328, T.I16, 'Obieg CO3 (konfiguracja)', writable=True),
    R(1330, T.I16, 'obieg CWU (konfiguracja)', kind=K.ENUM, options=NO_YES, writable=True),
    R(1332, T.I16, 'Wymagana temperatura pokojowa CO3 - komfort', scale=0.1, unit='°C', writable=True),
    R(1334, T.I16, 'Wymagana temperatura pokojowa CO3 - eko', scale=0.1, unit='°C', writable=True),
    R(1336, T.I16, 'Zabezpieczenie parownika deltaTo', scale=0.1, unit='°C', writable=True),
    R(1338, T.I16, 'Zabezpieczenie parownika Ho', scale=0.1, unit='°C', writable=True),
    R(1340, T.I16, 'Zabezpieczenie parownika Timer', unit='s', writable=True),
    R(1342, T.I16, 'Zabezpieczenie parownika Zo', unit='s', writable=True),
    R(1344, T.I16, 'Zabezpieczenie parownika Two', scale=0.1, unit='°C', writable=True),
    R(1346, T.I16, 'Zabezpieczenie parownika TpZo', scale=0.1, unit='°C', writable=True),
    R(1348, T.I16, 'Zabezpieczenie parownika HpZo', scale=0.1, unit='°C', writable=True),
    R(1350, T.I16, 'Koperta pracy - punkt A, temp. zewnętrzna', scale=0.1, unit='°C', writable=True),
    R(1352, T.I16, 'Koperta pracy - punkt A, T6', scale=0.1, unit='°C', writable=True),
    R(1354, T.I16, 'Koperta pracy - punkt B, temp. zewnętrzna', scale=0.1, unit='°C', writable=True),
    R(1356, T.I16, 'Koperta pracy - punkt B, T6', scale=0.1, unit='°C', writable=True),
    R(1358, T.I16, 'Koperta pracy - punkt C, temp. zewnętrzna', scale=0.1, unit='°C', writable=True),
    R(1360, T.I16, 'Koperta pracy - punkt C, T6', scale=0.1, unit='°C', writable=True),
    R(1362, T.I16, 'Koperta pracy - punkt D, temp. zewnętrzna', scale=0.1, unit='°C', writable=True),
    R(1364, T.I16, 'Automatyczne włączenie/wyłączenie CO', kind=K.ENUM, options=NO_YES, writable=True),
    R(1366, T.I16, 'Temperatura trybu auto CO', scale=0.1, unit='°C', writable=True),
    R(1368, T.I16, 'Połowa histerezy trybu auto CO', scale=0.1, unit='°C', writable=True),
    R(1370, T.I16, 'Włączenie grzałki CWU', kind=K.ENUM, options=NO_YES, writable=True),
    R(1372, T.I16, 'Tryb goście', kind=K.ENUM, options={0: 'wyłączony', 1: 'włączony'}, writable=True),
    R(1374, T.I16, 'Blokada kotla CWU w trybie ekonomicznym', kind=K.ENUM, options=NO_YES, writable=True),
    R(1376, T.I16, 'Timer dla przyrostów temperatury KCWU', unit='min', writable=True),
    R(1378, T.I16, 'Max. Temp. zewnętrzna uruchomienia KCWU', scale=0.1, unit='°C', writable=True),
    R(1380, T.I16, 'Rezerwa', writable=True),
    R(1390, T.U32, 'program czasowy HP – włącz/wyłącz Pn-Pt_low', kind=K.SCHEDULE, writable=True),
    R(1394, T.U32, 'program czasowy HP – włącz/wyłącz So_low', kind=K.SCHEDULE, writable=True),
    R(1398, T.U32, 'program czasowy HP – włącz/wyłącz Nd_low', kind=K.SCHEDULE, writable=True),
    R(1402, T.I16, 'Temp.T14 poniżej której aktywny program czasowy HP', scale=0.1, unit='°C', writable=True),
    R(1404, T.I16, 'Wolny', writable=True),
    R(1406, T.I16, 'Wolny', scale=0.1, writable=True),
    R(1408, T.I16, 'Tn nadwyżka do wyłączenia sprężarki CO sch.nr 8, 6 (T6 > histereza + Tn)', scale=0.1, unit='°C', writable=True),
    R(1410, T.I16, 'włączenie grzałki CO.', writable=True),
    R(1412, T.I16, 'Timer dla przyrostów temperatury KCO', unit='min', writable=True),
    R(1414, T.I16, 'Max. Temp. zewnętrzna uruchomienia KCO', scale=0.1, unit='°C', writable=True),
    R(1416, T.I16, 'Tp dla spełnienia warunku 2 dla rozmrażania', scale=0.1, unit='°C', writable=True),
    R(1418, T.I16, 'Wolny P1418', writable=True),
    R(1420, T.I16, 'Wolny P1420', writable=True),
    R(1422, T.I16, 'Temperatura uruchomienia pomp obiegowych CO', scale=0.1, unit='°C', writable=True),
    R(1424, T.I16, 'Zezwolenie na pracę grzałek powyżej wymaganej T14 gdy sprężarka wyłączona?', writable=True),
    R(1426, T.U32, 'program czasowy dla obiegu CO3 – włącz/wyłącz Pn-Pt.', kind=K.SCHEDULE, writable=True),
    R(1430, T.U32, 'program czasowy dla obiegu CO3 – włącz/wyłącz So.', kind=K.SCHEDULE, writable=True),
    R(1434, T.U32, 'program czasowy dla obiegu CO3 – włącz/wyłącz Nd.', kind=K.SCHEDULE, writable=True),
    R(1438, T.U32, 'program czasowy dla obiegu CO3 – eko/komfort Pn-Pt', kind=K.SCHEDULE, writable=True),
    R(1442, T.U32, 'program czasowy dla obiegu CO3 – eko/komfort So', kind=K.SCHEDULE, writable=True),
    R(1446, T.U32, 'program czasowy dla obiegu CO3 – eko/komfort Nd.', kind=K.SCHEDULE, writable=True),
    R(1450, T.I16, 'Pomiar temperatury pokojowej', kind=K.ENUM, options={0: 'analogowy NTC5K', 1: 'cyfrowy termostat', 2: 'cyfrowy odwrócony', 3: 'termostat roz. grzanie/chłodzenie', 4: 'termostat zw. grzanie/chłodzenie'}, writable=True),
)
# fmt: on

REGISTERS_BY_ADDRESS: dict[int, Register] = {reg.address: reg for reg in PCCO_REGISTERS}

# Read requests of ekontrol (start, number of bytes), every ~56.6 s; they cover all registers above
# Zapytania odczytu ekontrol (początek, liczba bajtów), co ok. 56,6 s; obejmują wszystkie rejestry
PCCO_READ_BLOCKS: tuple[tuple[int, int], ...] = (
    (100, 60), (160, 56), (300, 60), (360, 58), (418, 60), (478, 12), (998, 60),
    (1058, 60), (1118, 60), (1178, 60), (1238, 58), (1296, 60), (1356, 60), (1416, 36),
)  # fmt: skip
