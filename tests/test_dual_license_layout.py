"""A dual-licensed folder is laid out so that a code host can tell which licences it is under.

GitHub reads the file named ``LICENSE`` first. In ``aimarket-protocol`` and ``mcp-tool-set-digest`` that name held
a note explaining the dual licence. A note matches no licence text, so both public repositories were shown as
having no licence (the API said ``NOASSERTION``) from their first mirror until 31 December 2026: a specification
that others are asked to implement, with no licence a reader could see. The licence texts beside the note were fine:
``LICENSE-APACHE`` is the file GitHub recognises in ``aimarket-hub``, ``LICENSE-MIT`` the one it recognises at the
root. ``serde-rs/serde`` has the same two files and no ``LICENSE``, and GitHub reports Apache-2.0 for it.

So the note is ``LICENSING.md``, and no dual-licensed folder may hold a file that a host reads before the texts.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

# Names a licence detector takes before LICENSE-APACHE and LICENSE-MIT.
READ_FIRST = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "COPYING", "COPYING.md")
DUAL = sorted(d.name for d in ROOT.iterdir()
              if d.is_dir() and (d / "LICENSE-APACHE").is_file() and (d / "LICENSE-MIT").is_file())
CC_BY_4_SHA256 = "9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411"


def _satellites() -> list[dict]:
    text = (ROOT / "scripts" / "satellite-map.yaml").read_text(encoding="utf-8")
    return [s for s in (yaml.safe_load(text) or {}).get("satellites", []) if isinstance(s, dict)]


def test_the_dual_licensed_folders_are_the_ones_we_know():
    assert {"aimarket-protocol", "mcp-tool-set-digest", "mcp-token-cost"} <= set(DUAL)


@pytest.mark.parametrize("folder", DUAL)
def test_no_file_is_read_before_the_licence_texts(folder):
    present = [name for name in READ_FIRST if (ROOT / folder / name).exists()]
    assert present == [], f"{folder}/{present[0]} would be read instead of LICENSE-APACHE and LICENSE-MIT"


@pytest.mark.parametrize("folder", DUAL)
def test_the_two_texts_are_the_ones_a_host_already_recognises(folder):
    assert (ROOT / folder / "LICENSE-APACHE").read_bytes() == (ROOT / "aimarket-hub" / "LICENSE").read_bytes()
    mit = (ROOT / folder / "LICENSE-MIT").read_text(encoding="utf-8").splitlines()
    known = (ROOT / "LICENSE").read_text(encoding="utf-8").splitlines()
    assert mit[0] == "MIT License" and mit[2].startswith("Copyright (c) ")
    assert mit[:2] + mit[3:] == known[:2] + known[3:], "only the copyright line may differ"


@pytest.mark.parametrize("folder", ["aimarket-protocol", "mcp-tool-set-digest"])
def test_the_note_that_explains_the_choice_is_kept_under_another_name(folder):
    note = (ROOT / folder / "LICENSING.md").read_text(encoding="utf-8")
    assert "LICENSE-APACHE" in note and "LICENSE-MIT" in note and "at your option" in note
    readme = (ROOT / folder / "README.md").read_text(encoding="utf-8")
    assert "LICENSING.md" in readme
    assert 'href="LICENSE"' not in readme and "`LICENSE`" not in readme, "a link to the file that is gone"


def test_the_specification_text_has_its_own_licence_file():
    """mcp-tool-set-digest: the text is CC BY 4.0, the code Apache-2.0 OR MIT. Each has a file a host can match."""
    text = (ROOT / "mcp-tool-set-digest" / "LICENSE-CC-BY-4.0").read_bytes()
    assert hashlib.sha256(text).hexdigest() == CC_BY_4_SHA256, "the legal code as Creative Commons publishes it"
    assert text.startswith(b"Attribution 4.0 International\n")
    assert b"Creative Commons Attribution 4.0 International Public License" in text
    assert "LICENSE-CC-BY-4.0" in (ROOT / "mcp-tool-set-digest" / "LICENSING.md").read_text(encoding="utf-8")


def test_the_map_names_the_note_and_the_readme_badge_links_it():
    from inject_readme_badges import badge_block

    by_id = {s.get("id"): s for s in _satellites()}
    for sat_id in ("aimarket-protocol", "mcp-tool-set-digest"):
        sat = by_id[sat_id]
        assert sat.get("license_path") == "LICENSING.md"
        assert (ROOT / sat_id / sat["license_path"]).is_file()
        block = badge_block({**sat, "_org": "alexar76"})
        assert f"https://github.com/alexar76/{sat['repo']}/blob/main/LICENSING.md" in block
        assert "/blob/main/LICENSE\"" not in block
    # A repository with one licence still links its LICENSE.
    assert "/blob/main/LICENSE\"" in badge_block({"repo": "warden", "license": "MIT", "_org": "alexar76"})
