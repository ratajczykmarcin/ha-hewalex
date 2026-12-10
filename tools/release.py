#!/usr/bin/env python3
"""Prepare a release: bump the version and move "Unreleased" changes under it.

Przygotowanie wydania: podbija wersję i przenosi zmiany z „Unreleased” pod nią.

The script only edits files and prints what to do next; it does not commit, tag or push.
Skrypt tylko zmienia pliki i wypisuje kolejne kroki; nie robi commita, tagu ani pusha.

Usage / Użycie:
    .venv/Scripts/python tools/release.py 0.2.0          # bump / podbicie wersji
    .venv/Scripts/python tools/release.py --notes 0.2.0  # release text / opis wydania

Release steps / kroki wydania:
    1. release.py X.Y.Z, review, commit "Release vX.Y.Z"
    2. git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin main vX.Y.Z
    3. GitHub: Releases -> Draft a new release -> tag vX.Y.Z, text from --notes
    HACS then offers the new version as an update in Home Assistant.
    HACS pokaże wtedy nową wersję jako aktualizację w Home Assistant.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "custom_components" / "hewalex" / "manifest.json"
CHANGELOG = ROOT / "CHANGELOG.md"
REPO_URL = "https://github.com/ratajczykmarcin/ha-hewalex"

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
MANIFEST_VERSION_RE = re.compile(r'("version":\s*")([^"]+)(")')
SECTION_RE = re.compile(r"^## \[([^\]]+)\]", re.MULTILINE)


def parse(version: str) -> tuple[int, ...]:
    if not VERSION_RE.match(version):
        raise ValueError(f"not a version X.Y.Z / to nie jest wersja X.Y.Z: {version}")
    return tuple(int(part) for part in version.split("."))


def manifest_version(text: str) -> str:
    match = MANIFEST_VERSION_RE.search(text)
    if match is None:
        raise ValueError("no version in manifest.json / brak wersji w manifest.json")
    return match.group(2)


def released_versions(changelog: str) -> list[str]:
    """Released versions, newest first / wydane wersje, od najnowszej."""
    return [name for name in SECTION_RE.findall(changelog) if name != "Unreleased"]


def section(changelog: str, version: str) -> str:
    """Body of one changelog section / treść jednej sekcji changeloga."""
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[)", changelog,
                      re.MULTILINE | re.DOTALL)  # fmt: skip
    if match is None:
        raise ValueError(f"no section {version} in CHANGELOG.md / brak sekcji {version}")
    return match.group(1).strip()


def bump_changelog(changelog: str, version: str, today: str) -> str:
    """Move "Unreleased" under a new version and update the links.

    Przenosi „Unreleased” pod nową wersję i aktualizuje odnośniki.
    """
    if not section(changelog, "Unreleased"):
        raise ValueError("nothing under [Unreleased] / brak zmian w [Unreleased]")
    previous = released_versions(changelog)
    changelog = changelog.replace(
        "## [Unreleased]\n", f"## [Unreleased]\n\n## [{version}] - {today}\n", 1
    )
    changelog = re.sub(
        r"^\[Unreleased\]: .*$",
        f"[Unreleased]: {REPO_URL}/compare/v{version}...HEAD",
        changelog,
        count=1,
        flags=re.MULTILINE,
    )
    link = (
        f"{REPO_URL}/compare/v{previous[0]}...v{version}"
        if previous
        else f"{REPO_URL}/releases/tag/v{version}"
    )
    return re.sub(
        r"^(\[Unreleased\]: .*\n)", rf"\g<1>[{version}]: {link}\n", changelog, count=1,
        flags=re.MULTILINE,
    )  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare a release / przygotuj wydanie")
    parser.add_argument("version", help="new version X.Y.Z / nowa wersja")
    parser.add_argument("--notes", action="store_true", help="print release text only")
    args = parser.parse_args()

    changelog = CHANGELOG.read_text(encoding="utf-8")
    if args.notes:
        print(section(changelog, args.version))
        return 0

    manifest = MANIFEST.read_text(encoding="utf-8")
    current = manifest_version(manifest)
    if parse(args.version) <= parse(current):
        print(f"{args.version} is not newer than {current} / nie jest nowsza niż {current}")
        return 1
    CHANGELOG.write_text(
        bump_changelog(changelog, args.version, date.today().isoformat()), encoding="utf-8"
    )
    MANIFEST.write_text(
        MANIFEST_VERSION_RE.sub(rf"\g<1>{args.version}\g<3>", manifest, count=1),
        encoding="utf-8",
    )
    print(f"Version / wersja {current} -> {args.version}. Next / dalej:")
    print(f'  git commit -am "Release v{args.version}"')
    print(f'  git tag -a v{args.version} -m "v{args.version}"')
    print(f"  git push origin main v{args.version}")
    print(f"  {REPO_URL}/releases/new?tag=v{args.version}  (text: release.py --notes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
