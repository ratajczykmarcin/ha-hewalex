"""One-off generator of geco/registers.py from the private Node-RED flow (not committed).

Generator geco/registers.py z prywatnego flow Node-RED (nie trafia do repozytorium).
"""

import html
import json
import re
import sys

flows_path, out_path = sys.argv[1], sys.argv[2]
flows = json.load(open(flows_path, encoding="utf-8"))
by_id = {n["id"]: n for n in flows}

# --- parameter list / lista parametrów ---
func = by_id["b72874c2f92981e6"]["func"]
start = func.index("local = {") + 8
depth = 0
for i in range(start, len(func)):
    if func[i] == "{":
        depth += 1
    elif func[i] == "}":
        depth -= 1
        if depth == 0:
            end = i
            break
params = json.loads(func[start : end + 1])

# --- decoder types (current v2 decoders only) / typy z dekoderów (tylko v2) ---
V1_PARSERS = {"1aac35bb897fd7d2", "5e931f3883b11857"}  # old 1364 / 1424 decoders
dec = {}
for f in flows:
    if f["type"] != "function" or not f.get("name", "").startswith("Odpowied"):
        continue
    m = re.search(r"adresPoczatkowy == (\d+)", f["func"])
    lm = re.search(r"byteLength == (\d+)", f["func"])
    if not m:
        continue
    blk = int(m.group(1))
    if blk == 1296 and lm.group(1) == "74":
        continue  # old v1 block / stary blok v1
    sw = by_id[f["wires"][0][0]]
    ch = by_id[sw["wires"][0][0]]
    parser = by_id[ch["wires"][0][0]]
    if parser["id"] in V1_PARSERS:
        continue
    for it in parser["items"]:
        if not it["name"].startswith("p"):
            continue
        reg = blk + it["offset"] - 18
        dec[reg] = (it["type"], float(it["scale"]))

TYPE_MAP = {
    "int16le": "I16",
    "uint16le": "U16",
    "uint32le": "U32",
    "int8": "U8",
    "uint8": "U8",
    "int16be": "I16",  # Node-RED bug (p1082) - LE is correct / błąd Node-RED, poprawne LE
}

# --- manual corrections from analysis / ręczne poprawki z analizy ---
TYPE_OVERRIDE = {
    116: "U8",  # bytes 02 61; ekontrol shows 2 / ekontrol pokazuje 2
    128: "U16",
    196: "U32",  # 4-byte bitfield / 4-bajtowe pole bitowe
    208: "U32",
    1430: "U32",
    1434: "U32",
    1438: "U32",
    1442: "U32",
    1446: "U32",
    # Compressor levels of heat pumps 1-8: one byte each (Node-RED read 2 bytes)
    # Stopnie wysterowania sprężarek 1-8: po jednym bajcie (Node-RED czytał 2 bajty)
    **{a: "U8" for a in range(200, 208)},
}
NO_OPTIONS = {330}  # pressure, list wrongly had status options / ciśnienie, lista miała błędne opcje
NAME_PREFIX = [(300, 350, "PC1 - "), (350, 400, "PC2 - ")]
SCALE_OVERRIDE = {
    1022: 0.1,  # confirmed by user / potwierdzone przez użytkownika
    1026: 0.1,
    1048: 0.1,
    1060: 0.1,
    1028: 0.1,  # sensor correction -5..5 / korekta czujnika
    1286: 1.0,  # heating curve number / numer krzywej
}
NAME_OVERRIDE = {
    120: "Zegar - rok (od 2000)",
    121: "Zegar - miesiąc",
    122: "Zegar - dzień",
    123: "Zegar - dzień tygodnia",
    124: "Zegar - godzina",
    125: "Zegar - minuta",
    126: "Zegar - sekunda",
    127: "Zegar - rezerwa",
    138: "temp. czynnika za drugim skraplaczem - T5",
    158: "temp. T15 (u użytkownika czujnik przepływu S15)",
    1046: "rejestr 1046 (opis niepewny: rozmrażanie manualne lub typ AC/DC)",
    1262: "Max. bieg sprężarki dla PV / magazynu ciepła",
    1264: "rejestr 1264 (znaczenie nieznane)",
    380: "ciśnienie czynnika w skraplaczu - HP",
    352: "temp. czynnika w parowniku - Tp",
    354: "temp. czynnika za sprężarką - Td",
    366: "stopień otwarcia zaworu rozprężnego EV2",
    316: "stopień otwarcia zaworu rozprężnego EV1",
    1246: "Program czasowy magazynu ciepła - Pn-Pt",
    1250: "Program czasowy magazynu ciepła - So",
    1254: "Program czasowy magazynu ciepła - Nd",
    1266: "Wymagana temperatura pokojowa CO2 - eko (chłodzenie)",
    1268: "Wymagana temperatura pokojowa CO3 - eko (chłodzenie)",
    1322: "Min. temp. zasilania od krzywej obwodu CO2",
    1324: "Max. temp. zasilania od krzywej obwodu CO2",
    470: "rejestr 470 (opis 'Tryb cichy' niepewny)",
    1136: "Tryb cichy - program czasowy",
}
UNIT_OVERRIDE = {
    1266: "°C",
    1268: "°C",
    1244: "°C",
    466: "°C",
    470: "°C",
    1408: "°C",
    1032: "°C",
    1166: "°C",
    1416: "°C",
    1422: "°C",
    1424: None,  # on/off flag / flaga
    1262: None,
    1264: None,
    200: None,
    201: None,
}
DAYS = ("niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota")
SKIP_KEYS = {"sch", "date_change"}

UNITS = {
    "°C": "°C",
    "˚C": "°C",
    "C": "°C",
    "A": "A",
    "V": "V",
    "Hz": "Hz",
    "Bar": "bar",
    "%": "%",
    "s": "s",
    "S": "s",
    "min": "min",
    "Min": "min",
    "rpm": "rpm",
}


def clean(text) -> str:
    if text is None:
        return ""
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace(" ", " ")
    text = re.sub(r"^stats[_ ]", "", text)
    if "_" in text and " " not in text.strip():
        text = text.replace("_", " ")
    text = text.replace("zawysoka", "za wysoka")
    text = re.sub(r"^\d{4} - ", "", text)  # "1144 - ..." -> "..."
    return re.sub(r"\s+", " ", text).strip()


GENERIC = re.compile(r"^(g426p02|G426P02|Wolny|Rezerwa|Rrezerwa|0x00)", re.I)


def best_name(p: dict) -> str:
    name = clean(p.get("name"))
    chart = clean(p.get("name_chart"))
    if (not name or GENERIC.match(name)) and chart and not GENERIC.match(chart):
        return chart
    return name


rows = []
for key, p in params.items():
    if key in SKIP_KEYS or not key.startswith("p"):
        continue
    adr = p.get("adr")
    if adr is None or adr >= 100000:
        continue  # pseudo parameters / pseudo-parametry
    size = p.get("b")
    if adr in dec:
        typ, scale = TYPE_MAP[dec[adr][0]], dec[adr][1]
    elif size in (1, 2, 4):
        typ, scale = {1: "U8", 2: "I16", 4: "U32"}[size], 1.0
    else:
        continue  # reserved block / blok rezerwy
    typ = TYPE_OVERRIDE.get(adr, typ)
    scale = SCALE_OVERRIDE.get(adr, scale)
    if adr in UNIT_OVERRIDE:
        unit = UNIT_OVERRIDE[adr]
    else:
        unit = UNITS.get((p.get("unit") or "").strip())
    name = NAME_OVERRIDE.get(adr) or best_name(p) or f"rejestr {adr}"
    for low, high, prefix in NAME_PREFIX:
        if low <= adr < high and not name.startswith(prefix):
            name = prefix + re.sub(r"^(Pompa ciepla nr [12]|Heat pump no 2) ", "", name)
    if adr in NO_OPTIONS:
        p = {k: v for k, v in p.items() if k != "form_array"}
    writable = p.get("action") == "r/w"
    kind = "NUMBER"
    options = None
    bits = None
    if p.get("form") == "programGodzinowy":
        kind = "SCHEDULE"
    elif p.get("array_bits_text"):
        texts = [clean(t) for t in p["array_bits_text"]]
        while texts and not texts[-1]:
            texts.pop()
        if texts:
            kind = "BITS"
            bits = tuple(texts)
    elif p.get("form_array"):
        fa = p["form_array"]
        if isinstance(fa, dict):
            options = {int(k): clean(v) for k, v in fa.items()}
        else:
            options = {i: clean(v).replace("_", " ") for i, v in enumerate(fa)}
        if adr == 123:
            options = dict(enumerate(DAYS))
        kind = "ENUM"
    if adr == 1372:
        options = {0: "wyłączony", 1: "włączony"}  # list had a typo / w liście była literówka
        kind = "ENUM"
    rows.append((adr, typ, scale, unit, name, writable, kind, options, bits))

rows.append((76, "U16", 1.0, None, "Flaga odpytywana przez ekontrol co ok. 2 s (znaczenie nieznane)",
             False, "NUMBER", None, None))
rows.sort()

# Shared option dictionaries / wspólne słowniki opcji
SENSOR_STATUS = {
    0: "pomiar niepewny",
    1: "pomiar poprawny",
    2: "awaria: za wysoka temperatura lub zwarcie",
    3: "awaria: za niska temperatura lub rozwarcie",
}
HP_SENSOR_STATUS = {0: "niepewny", 1: "OK", 4: "awaria"}
NO_YES = {0: "nie", 1: "tak"}
CONSTANTS = []


def py(v) -> str:
    if isinstance(v, dict):
        vals = set(v.values())
        if vals & {"pomiar niepewny", "pomiar poprawny"}:
            return "SENSOR_STATUS"
        if set(v) == {0, 1, 4}:
            return "HP_SENSOR_STATUS"
        if v == NO_YES:
            return "NO_YES"
    return repr(v)


lines = []
for adr, typ, scale, unit, name, writable, kind, options, bits in rows:
    args = [f"{adr}", f"T.{typ}", f"{py(name)}"]
    if scale != 1.0:
        args.append(f"scale={scale}")
    if unit:
        args.append(f"unit={py(unit)}")
    if kind != "NUMBER":
        args.append(f"kind=K.{kind}")
    if options:
        args.append(f"options={py(options)}")
    if bits:
        args.append(f"bits={py(bits)}")
    if writable:
        args.append("writable=True")
    lines.append(f"    R({', '.join(args)}),")

open(out_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(f"{len(rows)} registers written to {out_path}")
