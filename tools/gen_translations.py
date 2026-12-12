#!/usr/bin/env python3
"""Write entity names from catalog.py into translations/en.json and pl.json.

Zapisuje nazwy encji z catalog.py do translations/en.json i pl.json.

Only the "entity" section is replaced; config flow and options texts are edited by hand.
Podmieniana jest tylko sekcja „entity”; teksty config flow i opcji edytuje się ręcznie.

Usage / Użycie:
    .venv/Scripts/python tools/gen_translations.py          # write / zapis
    .venv/Scripts/python tools/gen_translations.py --check  # only compare / tylko porównanie
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "hewalex"
LANGUAGES = ("en", "pl")


def load_catalog() -> ModuleType:
    """Load catalog.py without importing Home Assistant / bez importu Home Assistant."""
    spec = importlib.util.spec_from_file_location("hewalex_catalog", INTEGRATION / "catalog.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # needed by dataclasses / potrzebne dataclasses
    spec.loader.exec_module(module)
    return module


def render(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def updated(language: str, catalog: ModuleType) -> tuple[Path, str, str]:
    """(path, current text, text with generated entity names) / (ścieżka, obecny, nowy)."""
    path = INTEGRATION / "translations" / f"{language}.json"
    current = path.read_text(encoding="utf-8")
    document = json.loads(current)
    document["entity"] = catalog.translations(language)
    return path, current, render(document)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate entity translations")
    parser.add_argument("--check", action="store_true", help="fail if files are out of date")
    args = parser.parse_args()

    catalog = load_catalog()
    stale = []
    for language in LANGUAGES:
        path, current, new = updated(language, catalog)
        if current == new:
            continue
        stale.append(path.name)
        if not args.check:
            path.write_text(new, encoding="utf-8")
    if args.check and stale:
        print(f"Out of date / nieaktualne: {', '.join(stale)}. Run tools/gen_translations.py")
        return 1
    print("Updated / zaktualizowano: " + (", ".join(stale) if stale else "nothing / nic"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
