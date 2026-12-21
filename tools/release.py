#!/usr/bin/env python3
"""Prepare a release: bump the version and move "Unreleased" changes under it.

Przygotowanie wydania: podbija wersję i przenosi zmiany z „Unreleased” pod nią.

The script only edits files and prints what to do next; it does not commit, tag or push.
Skrypt tylko zmienia pliki i wypisuje kolejne kroki; nie robi commita, tagu ani pusha.

Usage / Użycie:
    .venv/Scripts/python tools/release.py 0.3.0          # stable / wersja stabilna
    .venv/Scripts/python tools/release.py 0.3.0b1        # beta (also aN, rcN) / beta
    .venv/Scripts/python tools/release.py --notes 0.3.0  # release text / opis wydania

Betas / bety:
    A beta gets its own changelog section. The stable version merges the sections of all its
    betas (and "Unreleased"), so users of stable versions see every change in one place.
    Beta ma własną sekcję w changelogu. Wersja stabilna łączy sekcje wszystkich swoich bet
    (i „Unreleased”), więc użytkownicy wersji stabilnych widzą wszystkie zmiany w jednym miejscu.

Release steps / kroki wydania:
    1. release.py X.Y.Z, review, commit "Release vX.Y.Z"
    2. git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin main vX.Y.Z
    3. GitHub: Releases -> Draft a new release -> tag vX.Y.Z, text from --notes;
       for a beta tick "Set as a pre-release" / dla bety zaznacz „Set as a pre-release”
    HACS then offers the new version as an update (betas only with its pre-release switch on).
    HACS pokaże wtedy nową wersję jako aktualizację (bety tylko z włączonym przełącznikiem).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "custom_components" / "hewalex" / "manifest.json"
CHANGELOG = ROOT / "CHANGELOG.md"
REPO_URL = "https://github.com/ratajczykmarcin/ha-hewalex"

# X.Y.Z with an optional pre-release: a1 (alpha), b1 (beta), rc1 (release candidate)
# X.Y.Z z opcjonalnym oznaczeniem: a1 (alfa), b1 (beta), rc1 (kandydat do wydania)
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+))?$")
_STAGES = {"a": 0, "b": 1, "rc": 2}
_FINAL = 3
MANIFEST_VERSION_RE = re.compile(r'("version":\s*")([^"]+)(")')
SECTION_RE = re.compile(r"^## \[([^\]]+)\]", re.MULTILINE)
LINK_RE = re.compile(r"^\[([^\]]+)\]: ")
# Order of subsections in a merged section / kolejność podsekcji w połączonej sekcji
SUBSECTIONS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")


def parse(version: str) -> tuple[int, int, int, int, int]:
    """Sortable key: 0.3.0a1 < 0.3.0b1 < 0.3.0rc1 < 0.3.0 < 0.3.1."""
    match = VERSION_RE.match(version)
    if match is None:
        raise ValueError(f"not a version X.Y.Z[bN] / to nie jest wersja X.Y.Z[bN]: {version}")
    major, minor, patch, stage, number = match.groups()
    rank = _STAGES[stage] if stage else _FINAL
    return (int(major), int(minor), int(patch), rank, int(number or 0))


def is_prerelease(version: str) -> bool:
    return parse(version)[3] != _FINAL


def base_version(version: str) -> str:
    """0.3.0b2 -> 0.3.0."""
    return ".".join(str(part) for part in parse(version)[:3])


def manifest_version(text: str) -> str:
    match = MANIFEST_VERSION_RE.search(text)
    if match is None:
        raise ValueError("no version in manifest.json / brak wersji w manifest.json")
    return match.group(2)


def released_versions(changelog: str) -> list[str]:
    """Released versions, newest first / wydane wersje, od najnowszej."""
    return [name for name in SECTION_RE.findall(changelog) if name != "Unreleased"]


@dataclass
class Section:
    name: str
    header: str  # e.g. "## [0.2.0] - 2026-12-12"
    body: str


@dataclass
class Changelog:
    """CHANGELOG.md split into parts / CHANGELOG.md podzielony na części."""

    head: str
    sections: list[Section] = field(default_factory=list)
    links: list[str] = field(default_factory=list)

    @classmethod
    def parse(cls, text: str) -> Changelog:
        lines = text.splitlines()
        changelog = cls(head="")
        head: list[str] = []
        body: list[str] = []
        current: Section | None = None
        for line in lines:
            if LINK_RE.match(line):
                changelog.links.append(line)
            elif match := SECTION_RE.match(line):
                if current is not None:
                    current.body = "\n".join(body).strip()
                current, body = Section(match.group(1), line, ""), []
                changelog.sections.append(current)
            elif current is None:
                head.append(line)
            else:
                body.append(line)
        if current is not None:
            current.body = "\n".join(body).strip()
        changelog.head = "\n".join(head).strip()
        return changelog

    def render(self) -> str:
        parts = [self.head]
        parts.extend(f"{s.header}\n\n{s.body}" if s.body else s.header for s in self.sections)
        parts.append("\n".join(self.links))
        return "\n\n".join(parts) + "\n"

    def get(self, name: str) -> Section:
        for item in self.sections:
            if item.name == name:
                return item
        raise ValueError(f"no section {name} in CHANGELOG.md / brak sekcji {name}")


def section(changelog: str, version: str) -> str:
    """Body of one changelog section / treść jednej sekcji changeloga."""
    return Changelog.parse(changelog).get(version).body


def _split(body: str) -> tuple[str, str]:
    """Text before the first subsection, and the subsections.

    Tekst przed pierwszą podsekcją oraz podsekcje.
    """
    match = re.search(r"^### ", body, flags=re.MULTILINE)
    if match is None:
        return body.strip(), ""
    return body[: match.start()].strip(), body[match.start() :]


def _merge(bodies: list[str], intro: str = "") -> str:
    """Join sections, grouping by subsection / łączy sekcje, grupując po podsekcjach.

    Text before the first subsection (e.g. "First beta of version 1.0.") belongs to its own
    release and is left out; ``intro`` goes on top.
    Tekst przed pierwszą podsekcją (np. „First beta of version 1.0.”) dotyczy tylko swojego
    wydania i jest pomijany; ``intro`` trafia na górę.
    """
    groups: dict[str, list[str]] = {}
    for body in bodies:
        for chunk in re.split(r"^### ", _split(body)[1], flags=re.MULTILINE):
            if not chunk.strip():
                continue
            title, _, text = chunk.partition("\n")
            groups.setdefault(title.strip(), []).append(text.strip())
    order = [t for t in SUBSECTIONS if t in groups] + [t for t in groups if t not in SUBSECTIONS]
    parts = [intro] if intro else []
    parts += [f"### {title}\n\n" + "\n".join(groups[title]) for title in order]
    return "\n\n".join(parts)


def bump_changelog(changelog: str, version: str, today: str) -> str:
    """Move "Unreleased" (and for a stable version its betas) under a new version.

    Przenosi „Unreleased” (a dla wersji stabilnej także jej bety) pod nową wersję.
    """
    document = Changelog.parse(changelog)
    unreleased = document.get("Unreleased")
    previous = released_versions(changelog)
    betas = [] if is_prerelease(version) else [
        name for name in previous if is_prerelease(name) and base_version(name) == version
    ]  # fmt: skip
    if not unreleased.body and not betas:
        raise ValueError("nothing under [Unreleased] / brak zmian w [Unreleased]")

    bodies = [document.get(name).body for name in reversed(betas)] + [unreleased.body]
    merged = _merge(bodies, _split(unreleased.body)[0]) if betas else unreleased.body
    new = Section(version, f"## [{version}] - {today}", merged)
    unreleased.body = ""
    kept = [s for s in document.sections if s.name not in betas and s is not unreleased]
    document.sections = [unreleased, new, *kept]

    # Compare a stable version with the previous stable one, a beta with the previous release
    # Wersję stabilną porównujemy z poprzednią stabilną, betę z poprzednim wydaniem
    others = [name for name in previous if name not in betas]
    if not is_prerelease(version):
        others = [name for name in others if not is_prerelease(name)]
    link = (
        f"{REPO_URL}/compare/v{others[0]}...v{version}"
        if others
        else f"{REPO_URL}/releases/tag/v{version}"
    )
    links = [line for line in document.links if LINK_RE.match(line).group(1) not in betas]  # type: ignore[union-attr]
    links = [line for line in links if not line.startswith("[Unreleased]: ")]
    document.links = [
        f"[Unreleased]: {REPO_URL}/compare/v{version}...HEAD",
        f"[{version}]: {link}",
        *links,
    ]
    return document.render()


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare a release / przygotuj wydanie")
    parser.add_argument("version", help="new version X.Y.Z or X.Y.ZbN / nowa wersja")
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
    if is_prerelease(args.version):
        print('  Beta: tick "Set as a pre-release" / zaznacz „Set as a pre-release”')
    return 0


if __name__ == "__main__":
    sys.exit(main())
