"""The profile README's WARDEN command names the version in warden/package.json.

On 2026-11-15, after WARDEN 0.27.0 reached npm, the GitHub profile still offered
`npx -y @aimarket/warden@0.26.0 scan` in all five languages: the release bumped every pin inside
warden/, and the profile lives outside it. A release that bumps warden/package.json now fails here
until the profile names the same version.

Since 2026-12-30 the release before it passes too. A version is prepared in main days before it reaches npm
(0.45.2 was in warden/package.json while npm served 0.45.1), and a reader who copies the command needs one that
npm serves. So the profile may name the prepared version or the release just before it, as CHANGELOG.md lists
them, and nothing older: on that day the profile still said 0.43.5, three releases behind, and this test had been
failing unread. The same file holds two more checks of what a reader copies from the profile: the SYMMARTYS
version, and the free-call examples, which must make a visitor id of the reader's own.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = ROOT / "scripts" / "profile-readme"
LANGUAGES = ("", ".ru", ".es", ".fr", ".zh")
PIN = re.compile(r"@aimarket/warden@(\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)")


RELEASE = re.compile(r"^## (\d+\.\d+\.\d+)\b", re.M)
SYMMARTYS = re.compile(r"(\d+\.\d+\.\d+)[^|\[\]]{0,16}\[PyPI\]\(https://pypi\.org/project/aimarket-symmartys/\)")


def _warden_version() -> str:
    return json.loads((ROOT / "warden" / "package.json").read_text(encoding="utf-8"))["version"]


def _warden_versions_a_reader_may_be_given() -> set[str]:
    """The version in package.json and the release listed just before it in the changelog."""
    current = _warden_version()
    released = RELEASE.findall((ROOT / "warden" / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert current in released, f"warden/CHANGELOG.md has no section for {current}"
    return set(released[released.index(current):released.index(current) + 2])


def test_the_changelog_gives_the_release_before_the_current_one():
    allowed = _warden_versions_a_reader_may_be_given()
    assert _warden_version() in allowed and len(allowed) == 2


@pytest.mark.parametrize("suffix", LANGUAGES, ids=lambda s: s.lstrip(".") or "en")
def test_profile_warden_command_names_the_current_version(suffix):
    text = (PROFILE_DIR / f"README{suffix}.md").read_text(encoding="utf-8")
    pins = PIN.findall(text)
    assert pins, f"README{suffix}.md no longer names an @aimarket/warden version"
    allowed = _warden_versions_a_reader_may_be_given()
    assert len(set(pins)) == 1 and set(pins) <= allowed, (
        f"README{suffix}.md pins {sorted(set(pins))}, warden/package.json is {_warden_version()} "
        f"(allowed: {sorted(allowed)})"
    )


@pytest.mark.parametrize("suffix", LANGUAGES, ids=lambda s: s.lstrip(".") or "en")
def test_profile_names_the_symmartys_version_of_the_package(suffix):
    import tomllib

    version = tomllib.loads((ROOT / "symmartys" / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    text = (PROFILE_DIR / f"README{suffix}.md").read_text(encoding="utf-8")
    assert SYMMARTYS.findall(text) == [version], f"README{suffix}.md: SYMMARTYS on PyPI is {version}"


def test_the_free_call_examples_make_a_visitor_id_of_the_readers_own():
    """The hub counts the free calls per visitor id. Until 2026-12-30 both examples printed one literal id, so every
    reader who copied them shared one allowance of five calls an hour, and the sixth call got 429 on a first try."""
    text = (PROFILE_DIR / "README.md").read_text(encoding="utf-8")
    header = re.findall(r"X-AIMarket-Sandbox-Visitor: ([^'\"\\\n]+)", text)
    assert header == ["$VISITOR"], header
    assert 'VISITOR="try-$(date +%s)"' in text
    argument = re.findall(r"sandbox_visitor=([^)\n]+)\)", text)
    assert argument == ["visitor"], argument
    assert 'visitor = f"try-{uuid.uuid4().hex[:8]}"' in text and "import uuid" in text
