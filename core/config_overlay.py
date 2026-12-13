"""Primary config overlay bootstrap and legacy JSON mirror under ``data/state/``."""

from __future__ import annotations

import json
import logging
from typing import Any

import yaml

from core.config_merge import ConfigLoadError, format_config_read_error, load_merged_config
from core.json_state import write_text_atomic
from core.paths import config_path, state_dir

logger = logging.getLogger(__name__)


def _legacy_state_config_json_path():
    return state_dir() / "config.json"


def sync_state_config_json_mirror(*, merged: dict[str, Any] | None = None) -> None:
    """Write merged platform config to ``data/state/config.json`` for operator scripts."""
    if merged is None:
        merged = load_merged_config(config_path())
    dest = _legacy_state_config_json_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(dest, json.dumps(merged, indent=2, ensure_ascii=False))


def ensure_primary_config_overlay() -> None:
    """Ensure the YAML overlay exists and the legacy JSON mirror is up to date."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        path.write_text("general: {}\n", encoding="utf-8")
        logger.info("Created empty config overlay at %s", path)
    try:
        sync_state_config_json_mirror()
    except Exception as exc:
        logger.warning("Could not sync legacy state config JSON mirror: %s", exc)


def patch_primary_overlay(updates: dict[str, Any]) -> None:
    """Apply dot-notation updates only if the existing overlay is safe to merge."""
    path = config_path()
    data: dict[str, Any] = {}
    try:
        if path.exists() or path.is_symlink():
            if not path.is_file():
                raise ConfigLoadError(f"Cannot patch {path}: expected a regular file") from None
            text = path.read_text(encoding="utf-8")
            loaded = yaml.safe_load(text)
            if loaded is None:
                # Empty documents and explicit null both decode as None.
                node = yaml.compose(text, Loader=yaml.SafeLoader)
                if node is None or node.value == "":
                    loaded = {}
            if not isinstance(loaded, dict):
                raise ConfigLoadError(f"Cannot patch {path}: expected a mapping") from None
            data = loaded
    except (OSError, ValueError, OverflowError, yaml.YAMLError) as exc:
        raise ConfigLoadError(f"Cannot patch {format_config_read_error(path, exc)}") from None

    for key, value in updates.items():
        parts = key.split(".")
        target = data
        for part in parts[:-1]:
            child = target.get(part)
            if not isinstance(child, dict):
                child = {}
                target[part] = child
            target = child
        target[parts[-1]] = value

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.dump(data, default_flow_style=False, allow_unicode=True),
        encoding="utf-8",
    )
    sync_state_config_json_mirror()
