"""Ranges of the settings (min, max, step) as the ekontrol portal gives them.

Zakresy nastaw (min, maks., krok) tak, jak podaje je portal ekontrol.

Source: the ekontrol portal's parameter list (2026); where it has none, the parameter list of
the old Node-RED flow. Values are in the register's unit (after scaling). They are shown as
entity attributes, as the old Node-RED setup did, and must be checked on the controller before
the integration writes settings (stage 6): the older Node-RED list differs for 18 settings
(e.g. a maximum of 65 instead of 75 °C).
Źródło: lista parametrów portalu ekontrol (2026); gdzie jej brak, lista parametrów dawnego
flow Node-RED. Wartości są w jednostce rejestru (po przeskalowaniu). Są pokazywane jako
atrybuty encji, tak jak w dawnej konfiguracji Node-RED, i trzeba je sprawdzić na sterowniku,
zanim integracja zacznie zapisywać nastawy (etap 6): starsza lista Node-RED różni się
w 18 nastawach (np. maksimum 65 zamiast 75 °C).
"""

from __future__ import annotations

# Settings the integration may write, with ranges agreed with the user (2026-12-24); LIMITS gives
# the range, hourly programs take any 24 hours / nastawy, które integracja może zapisywać, z
# zakresami ustalonymi z użytkownikiem (2026-12-24); zakres w LIMITS, programy godzinowe dowolne
WRITABLE: frozenset[int] = frozenset({
    1000,  # heat pump on (off stops all heating) / pompa ciepła (wyłączona nic nie grzeje)
    1012,  # hot water switch-on hysteresis / histereza załączenia CWU
    1022,  # heating switch-on hysteresis / histereza załączenia CO
    1070,  # hot water comfort / CWU komfort
    1072,  # hot water eco / CWU ekonomiczny
    1160,  # hot water heating on / grzanie CWU włączone
    1172,  # circuit 1 on / obieg CO1 włączony
    1176, 1178,  # circuit 1 room temperature comfort, eco / temp. pokojowa CO1 komfort, eko
    1192,  # circuit 1 heating curve number / numer krzywej grzania CO1
    1222,  # circuit 1 heating curve correction / korekta krzywej CO1
    1234,  # circuit 1 minimum supply temperature / min. temperatura zasilania CO1
    1236,  # circuit 1 maximum supply temperature / maks. temperatura zasilania CO1
    1246, 1250, 1254,  # heat storage program / program magazynu ciepła
    1258,  # heat storage water temperature / temperatura wody magazynu ciepła
    1262,  # maximum compressor gear for PV and heat storage / maks. bieg sprężarki dla PV
    1370,  # hot water heater / grzałka CWU
    1372,  # guest mode / tryb gości
    1378,  # bivalent temperature, hot water / temperatura biwalentna CWU
    1410,  # heating heater / grzałka CO
    1414,  # bivalent temperature, heating / temperatura biwalentna CO
})  # fmt: skip
# Pairs (minimum, maximum) that must stay in this order / pary, które muszą zachować kolejność
ORDERED: tuple[tuple[int, int], ...] = ((1234, 1236),)
# All 24 hours of an hourly program / wszystkie 24 godziny programu godzinowego
ALL_HOURS = 0x00FFFFFF

# address: (min, max, step or None) / adres: (min, maks., krok albo None)
LIMITS: dict[int, tuple[float, float, float | None]] = {
    400: (1, 20, 1),
    401: (1, 20, 1),
    1000: (0, 1, 1),
    1002: (0, 10, 1),
    1004: (0, 2, 1),
    1006: (1, 180, 1),
    1008: (1, 60, 1),
    1010: (1, 1200, 1),
    1012: (4, 15, 1),  # user 2026-12-24 (portal 2-15) / użytkownik
    1014: (1, 15, 1),
    1016: (0, 60, 1),
    1018: (18, 30, 1),
    1020: (-25, 25, 1),
    1022: (4, 15, 1),  # user 2026-12-24 (portal 1-15) / użytkownik
    1024: (10, 50, 1),
    1026: (0, 15, 0.1),
    1028: (-5, 5, 0.1),
    1030: (0, 1, 1),
    1032: (-25, 25, 1),
    1034: (1, 10, 0.1),
    1036: (1200, 3500, 50),
    1038: (2200, 4500, 50),
    1040: (1, 10, 0.1),
    1042: (1, 600, 1),
    1044: (1, 99, 1),
    1046: (0, 1, 1),
    1048: (0, 20, 0.1),
    1050: (0, 2, 1),
    1052: (0, 2, 1),
    1054: (1, 600, 1),
    1056: (-1, 11, 1),
    1058: (0, 1, 1),
    1060: (2, 15, 1),
    1062: (2, 15, 1),
    1064: (1, 1200, 1),
    1066: (1, 1200, 1),
    1068: (1, 20, 1),
    1070: (10, 65, 1),  # like CWU eco (portal 75) / jak CWU eko
    1072: (10, 65, 1),  # panel 10-65 °C, portal 75 (user 2026-12-24) / panel, portal 75
    1074: (0, 1, 1),
    1076: (20, 60, 1),
    1078: (0, 2, 1),
    1080: (1, 60, 1),
    1082: (1, 60, 1),
    1108: (0, 1, 1),
    1110: (0, 6, 1),
    1112: (0, 23, 1),
    1114: (0, 1, 1),
    1116: (0, 6, 1),
    1118: (0, 23, 1),
    1120: (0, 1, 1),
    1122: (0, 4, 1),
    1124: (0, 4, 1),
    1126: (-5, 5, 1),
    1128: (-5, 5, 1),
    1130: (-5, 5, 1),
    1132: (0, 1, 1),
    1134: (-32768, 32767, 1),
    1140: (-32768, 32767, 1),
    1142: (-32768, 32767, 1),
    1144: (-32768, 32767, 1),
    1146: (-32768, 32767, 1),
    1148: (-32768, 32767, 1),
    1150: (1, 10, 1),
    1152: (1, 10, 1),
    1154: (1, 500, 1),
    1156: (0, 1000, 1),
    1158: (0, 1, 1),
    1160: (0, 1, 1),
    1162: (0, 2, 1),
    1164: (0, 32, 1),
    1166: (-5, 5, 0.1),
    1168: (-1, 21, 1),
    1170: (0, 1, 1),
    1172: (0, 1, 1),
    1174: (0, 1, 1),
    1176: (10, 30, 0.1),
    1178: (10, 30, 0.1),
    1180: (0, 30, 0.5),
    1182: (10, 30, 0.1),
    1184: (0.2, 5, 0.1),
    1186: (10, 75, 1),
    1188: (10, 75, 1),
    1190: (0, 20, 1),
    1192: (0, 12, 1),
    1194: (1, 60, 1),
    1196: (1, 60, 1),
    1222: (-5, 7, 0.1),
    1224: (0, 3, 1),
    1226: (1, 60, 1),
    1228: (1, 60, 1),
    1230: (20, 40, 0.5),
    1232: (21, 50, 0.5),
    1234: (11, 64, 1),  # user 2026-12-24 (portal 74) / użytkownik
    1236: (25, 65, 1),  # user 2026-12-24 (portal 75) / użytkownik
    1238: (0, 1, 1),
    1240: (7, 25, 1),
    1242: (600, 1800, 1),
    1244: (0, 5, 0.1),
    1258: (25, 65, 1),  # user 2026-12-24 (portal 22-75) / użytkownik
    1260: (0, 1440, 1),
    1262: (1, 10, 1),  # compressor gear, user 2026-12-24 (portal 0-3600) / bieg sprężarki
    1264: (0, 3600, 1),
    1266: (0, 30, 0.1),
    1268: (0, 30, 1),
    1270: (0, 1, 1),
    1272: (1, 75, 1),
    1274: (10, 30, 0.1),
    1276: (10, 30, 0.1),
    1278: (0.2, 5, 0.1),
    1280: (10, 75, 1),
    1282: (10, 75, 1),
    1284: (0, 20, 1),
    1286: (0, 12, 1),
    1312: (-5, 7, 0.1),
    1314: (0, 3, 1),
    1316: (1, 60, 1),
    1318: (1, 60, 1),
    1320: (20, 40, 0.5),
    1322: (11, 74, 1),
    1324: (25, 75, 1),
    1326: (0, 1, 1),
    1328: (0, 1, 1),
    1330: (0, 1, 1),
    1332: (0, 30, 1),
    1334: (0, 30, 1),
    1336: (1, 15, 0.1),
    1338: (1, 5, 0.1),
    1340: (60, 3600, 1),
    1342: (60, 1800, 1),
    1344: (-15, 0, 0.1),
    1346: (-10, 0, 0.1),
    1348: (0, 10, 0.1),
    1362: (0, 1, 1),  # Node-RED
    1364: (0, 1, 1),
    1366: (4.9, 25, 0.1),
    1368: (1, 25.1, 0.1),
    1370: (0, 1, 1),
    1372: (0, 1, 1),
    1374: (0, 1, 1),
    1376: (1, 60, 1),
    1378: (-20, 50, 1),  # bivalent hot water, user 2026-12-26 (portal -25) / biwalentna CWU
    1402: (-25, 15, 1),
    1404: (1, 65535, 1),
    1406: (1, 65535, 1),
    1408: (2, 15, 1),
    1410: (0, 1, 1),
    1412: (1, 120, 1),
    1414: (-20, 50, 1),  # bivalent heating, user 2026-12-26 (portal -25) / biwalentna CO
    1416: (-32768, 32768, None),
    1418: (-32768, 32768, None),
    1420: (-32768, 32768, None),
    1422: (-32768, 32768, None),
    1424: (0, 1, None),
    1450: (0, 4, 1),
}
