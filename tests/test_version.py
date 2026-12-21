"""Version consistency and the release helper / zgodność wersji i narzędzie wydań."""

from __future__ import annotations

import pytest

from release import (
    CHANGELOG,
    MANIFEST,
    REPO_URL,
    Changelog,
    base_version,
    bump_changelog,
    is_prerelease,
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


def _add_unreleased(changelog: str, text: str) -> str:
    return changelog.replace("## [Unreleased]\n", f"## [Unreleased]\n\n{text}\n", 1)


def test_manifest_matches_changelog() -> None:
    # The manifest carries the newest released version / manifest ma najnowszą wydaną wersję
    version = manifest_version(MANIFEST.read_text(encoding="utf-8"))
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert released_versions(changelog)[0] == version
    assert "## [Unreleased]" in changelog
    parse(version)


def test_changelog_round_trip() -> None:
    # Parsing and writing back must not change the real file / bez zmian w prawdziwym pliku
    text = CHANGELOG.read_text(encoding="utf-8")
    assert Changelog.parse(text).render() == text
    assert Changelog.parse(SAMPLE).render() == SAMPLE


def test_bump_changelog() -> None:
    result = bump_changelog(SAMPLE, "0.2.0", "2026-12-11")
    assert released_versions(result) == ["0.2.0", "0.1.0"]
    assert section(result, "Unreleased") == ""
    assert section(result, "0.2.0") == "### Added\n\n- New entities."
    assert f"[Unreleased]: {REPO_URL}/compare/v0.2.0...HEAD" in result
    assert f"[0.2.0]: {REPO_URL}/compare/v0.1.0...v0.2.0" in result


def test_bump_needs_changes() -> None:
    with pytest.raises(ValueError):
        bump_changelog(bump_changelog(SAMPLE, "0.2.0", "2026-12-11"), "0.3.0", "2026-12-12")


def test_betas_then_stable() -> None:
    beta1 = bump_changelog(SAMPLE, "0.2.0b1", "2026-12-11")
    assert section(beta1, "0.2.0b1") == "### Added\n\n- New entities."
    assert f"[0.2.0b1]: {REPO_URL}/compare/v0.1.0...v0.2.0b1" in beta1

    beta2 = bump_changelog(
        _add_unreleased(beta1, "### Fixed\n\n- Beta bug."), "0.2.0b2", "2026-12-12"
    )
    assert released_versions(beta2) == ["0.2.0b2", "0.2.0b1", "0.1.0"]
    assert f"[0.2.0b2]: {REPO_URL}/compare/v0.2.0b1...v0.2.0b2" in beta2

    # The stable version gathers all its betas, even with nothing new in "Unreleased"
    # Wersja stabilna zbiera wszystkie swoje bety, nawet bez nowych zmian w „Unreleased”
    stable = bump_changelog(
        _add_unreleased(beta2, "### Added\n\n- Last touch."), "0.2.0", "2026-12-13"
    )
    assert released_versions(stable) == ["0.2.0", "0.1.0"]
    assert section(stable, "0.2.0") == (
        "### Added\n\n- New entities.\n- Last touch.\n\n### Fixed\n\n- Beta bug."
    )
    assert f"[0.2.0]: {REPO_URL}/compare/v0.1.0...v0.2.0" in stable
    assert "0.2.0b" not in stable  # beta sections and links are gone / bez sekcji bet

    assert bump_changelog(beta2, "0.2.0", "2026-12-13").count("- Beta bug.") == 1


def test_stable_leaves_out_beta_intros() -> None:
    # "First beta" describes only that beta; it must not become a subsection of the stable one
    # „First beta” dotyczy tylko tej bety; nie może zostać podsekcją wersji stabilnej
    beta1 = bump_changelog(
        SAMPLE.replace("### Added\n\n- New", "First beta.\n\n### Added\n\n- New", 1),
        "0.2.0b1",
        "2026-12-11",
    )
    assert section(beta1, "0.2.0b1").startswith("First beta.\n\n### Added")
    stable = bump_changelog(_add_unreleased(beta1, "Stable now."), "0.2.0", "2026-12-12")
    assert section(stable, "0.2.0") == "Stable now.\n\n### Added\n\n- New entities."


def test_parse_orders_prereleases() -> None:
    versions = ["0.3.1", "0.3.0", "0.3.0rc1", "0.3.0b2", "0.3.0b1", "0.3.0a1", "0.2.10"]
    assert sorted(versions, key=parse, reverse=True) == versions
    assert parse("0.10.2") > parse("0.9.9")
    assert is_prerelease("0.3.0b1")
    assert not is_prerelease("0.3.0")
    assert base_version("0.3.0rc2") == "0.3.0"
    for wrong in ("v1.0", "1.0", "1.0.0-beta.1", "1.0.0b"):
        with pytest.raises(ValueError):
            parse(wrong)
