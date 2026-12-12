"""Version consistency and the release helper / zgodność wersji i narzędzie wydań."""

from __future__ import annotations

import pytest

from release import (
    CHANGELOG,
    MANIFEST,
    bump_changelog,
    manifest_version,
    parse,
    released_versions,
    section,
)

SAMPLE = """# Changelog

## [Unreleased]

### Added

- New entities.

## [0.1.0] - 2026-12-10

### Added

- First.

[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ratajczykmarcin/ha-hewalex/releases/tag/v0.1.0
"""


def test_manifest_matches_changelog() -> None:
    # The manifest carries the newest released version / manifest ma najnowszą wydaną wersję
    version = manifest_version(MANIFEST.read_text(encoding="utf-8"))
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert released_versions(changelog)[0] == version
    assert "## [Unreleased]" in changelog
    parse(version)


def test_bump_changelog() -> None:
    result = bump_changelog(SAMPLE, "0.2.0", "2026-12-11")
    assert released_versions(result) == ["0.2.0", "0.1.0"]
    assert section(result, "Unreleased") == ""
    assert section(result, "0.2.0") == "### Added\n\n- New entities."
    assert (
        "[Unreleased]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.2.0...HEAD"
        in result
    )
    assert (
        "[0.2.0]: https://github.com/ratajczykmarcin/ha-hewalex/compare/v0.1.0...v0.2.0" in result
    )


def test_bump_needs_changes() -> None:
    with pytest.raises(ValueError):
        bump_changelog(bump_changelog(SAMPLE, "0.2.0", "2026-12-11"), "0.3.0", "2026-12-12")


def test_parse() -> None:
    assert parse("0.10.2") > parse("0.9.9")
    with pytest.raises(ValueError):
        parse("v1.0")
