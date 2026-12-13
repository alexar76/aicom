"""Tests for config overlay bootstrap and legacy JSON mirror."""

from __future__ import annotations

import json
import traceback
from pathlib import Path

import pytest
import yaml

from core.config_merge import ConfigLoadError
from core.config_overlay import ensure_primary_config_overlay, patch_primary_overlay


def test_ensure_primary_config_overlay_creates_json_mirror(tmp_path, monkeypatch):
    data = tmp_path / "data"
    overlay = data / "config" / "admin_config_overlay.yaml"
    fragments = tmp_path / "config" / "fragments"
    fragments.mkdir(parents=True)
    (fragments / "10-general.yaml").write_text(
        "general:\n  platform_name: Test Factory\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(data))
    monkeypatch.setenv("AIFACTORY_CONFIG_YAML", str(overlay))
    monkeypatch.setenv("AIFACTORY_CONFIG_FRAGMENTS_DIR", str(fragments))

    ensure_primary_config_overlay()

    assert overlay.is_file()
    mirror = data / "state" / "config.json"
    assert mirror.is_file()
    doc = json.loads(mirror.read_text(encoding="utf-8"))
    assert doc["general"]["platform_name"] == "Test Factory"


def test_patch_primary_overlay_updates_yaml_and_mirror(tmp_path, monkeypatch):
    data = tmp_path / "data"
    overlay = data / "config" / "admin_config_overlay.yaml"
    overlay.parent.mkdir(parents=True)
    overlay.write_text("general:\n  factory_on_hold: true\n", encoding="utf-8")

    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(data))
    monkeypatch.setenv("AIFACTORY_CONFIG_YAML", str(overlay))
    monkeypatch.setenv("AIFACTORY_CONFIG_FRAGMENTS_DIR", str(tmp_path / "missing"))

    patch_primary_overlay({"general.factory_on_hold": False})

    saved = yaml.safe_load(overlay.read_text(encoding="utf-8"))
    assert saved["general"]["factory_on_hold"] is False
    mirror = json.loads((data / "state" / "config.json").read_text(encoding="utf-8"))
    assert mirror["general"]["factory_on_hold"] is False


@pytest.fixture
def patch_paths(tmp_path, monkeypatch):
    overlay = tmp_path / "config" / "overlay.yaml"
    mirror = tmp_path / "state" / "config.json"
    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("AIFACTORY_STATE_DIR", str(mirror.parent))
    monkeypatch.setenv("AIFACTORY_CONFIG_YAML", str(overlay))
    monkeypatch.setenv("AIFACTORY_CONFIG_FRAGMENTS_DIR", str(tmp_path / "missing"))
    return overlay, mirror


@pytest.mark.parametrize(("contents", "diagnostic"), [
    (b"provider:\n  api_key: [synthetic-key-canary}\n", "line 2, column "),
    (b"api_key: synthetic-key-canary\xff", "UnicodeDecodeError"),
    (b"- synthetic-key-canary\n", "expected a mapping"),
    (b"synthetic-key-canary\n", "expected a mapping"),
    (b"null\n", "expected a mapping"),
])
def test_invalid_overlay_cannot_be_overwritten_or_exposed(patch_paths, caplog, contents, diagnostic):
    overlay, mirror = patch_paths
    overlay.parent.mkdir()
    overlay.write_bytes(contents)
    mirror.parent.mkdir()
    mirror.write_bytes(b'{"keep": true}')

    with pytest.raises(ConfigLoadError) as error:
        patch_primary_overlay({"general.factory_on_hold": True})

    assert overlay.read_bytes() == contents
    assert mirror.read_bytes() == b'{"keep": true}'
    assert diagnostic in str(error.value)
    assert str(overlay) in str(error.value)
    rendered = caplog.text + "".join(traceback.format_exception(error.value))
    assert "synthetic-key-canary" not in rendered
    assert "api_key" not in rendered


def test_unreadable_overlay_leaves_both_files_alone(patch_paths, monkeypatch, caplog):
    overlay, mirror = patch_paths
    overlay.parent.mkdir()
    overlay.write_text("keep: true\n", encoding="utf-8")
    read_text = Path.read_text

    def unreadable(path, *args, **kwargs):
        if path == overlay:
            raise PermissionError("synthetic-key-canary")
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", unreadable)
    with pytest.raises(ConfigLoadError, match="PermissionError") as error:
        patch_primary_overlay({"general.factory_on_hold": True})
    assert overlay.read_bytes() == b"keep: true\n"
    assert not mirror.exists()
    assert "synthetic-key-canary" not in caplog.text + "".join(traceback.format_exception(error.value))


@pytest.mark.parametrize("contents", [None, "", "# placeholder\n", "---\n", "{}\n"])
def test_missing_or_empty_overlay_allows_initial_patch(patch_paths, contents):
    overlay, mirror = patch_paths
    if contents is not None:
        overlay.parent.mkdir()
        overlay.write_text(contents, encoding="utf-8")

    patch_primary_overlay({"general.factory_on_hold": True})

    assert yaml.safe_load(overlay.read_bytes()) == {"general": {"factory_on_hold": True}}
    assert json.loads(mirror.read_bytes())["general"]["factory_on_hold"] is True
