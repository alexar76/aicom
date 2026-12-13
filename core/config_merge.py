"""
Layered YAML configuration merge
================================
Bundled defaults live under ``config/fragments/*.yaml`` (sorted by filename).
The primary file (``AIFACTORY_CONFIG_YAML``, legacy ``AIFACTORY_CONFIG``, or ``/app/config.yaml``)
is merged on top so Admin → Settings and deployment overrides win over repo defaults.

See ``docs/configuration.md``.
"""

from __future__ import annotations

import copy
import logging
import os
import threading
from pathlib import Path
from typing import Any

import yaml

__all__ = [
    "ConfigLoadError",
    "config_yaml_path",
    "config_fragments_dir",
    "deep_merge",
    "format_config_read_error",
    "load_merged_config",
]


logger = logging.getLogger(__name__)


class ConfigLoadError(RuntimeError):
    """A config file exists but could not be used (unreadable, invalid YAML, not a mapping)."""


def config_yaml_path() -> Path:
    """Resolved primary config path (overlay / persisted admin edits).

    Precedence: ``AIFACTORY_CONFIG_YAML`` → ``AIFACTORY_CONFIG`` (legacy) → ``/app/config.yaml``.
    """
    p = os.environ.get("AIFACTORY_CONFIG_YAML") or os.environ.get("AIFACTORY_CONFIG") or "/app/config.yaml"
    return Path(p)


def config_fragments_dir(primary_path: Path) -> Path:
    """Directory of bundled ``*.yaml`` defaults (merged before the primary overlay).

    When the primary overlay lives on a persistent volume (e.g. ``/app/data/config/…``),
    set ``AIFACTORY_CONFIG_FRAGMENTS_DIR`` to the image path of fragments (typically
    ``/app/config/fragments``) so defaults still load. If unset, fragments are resolved as
    ``<parent of primary>/config/fragments`` (Docker: ``/app/config/fragments`` when primary is ``/app/config.yaml``).
    """
    raw = (os.environ.get("AIFACTORY_CONFIG_FRAGMENTS_DIR") or "").strip()
    if raw:
        return Path(raw)
    return primary_path.parent / "config" / "fragments"


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Return a new dict: ``base`` recursively updated with ``overlay`` (overlay wins)."""
    out = copy.deepcopy(base)
    for key, val in overlay.items():
        if key in out and isinstance(out[key], dict) and isinstance(val, dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


# Parsed configs by primary path, with the fingerprint they were parsed from. The pipeline
# worker asks for the config once per product per cycle (the pause and focus checks): on
# factory-vps on 2026-10-23 re-parsing the YAML was 92% of the worker's CPU, about one core,
# for files that change when an operator saves settings. A stat of each file decides now.
_CACHE: dict[str, tuple[tuple[Any, ...], dict[str, Any], tuple[str, ...]]] = {}
_CACHE_LOCK = threading.Lock()
# What _apply_runtime_path_resolution and config_fragments_dir read besides the files.
_ENV_KEYS = ("AIFACTORY_CONFIG_FRAGMENTS_DIR", "AIFACTORY_DATA_ROOT", "AIFACTORY_GIT_REPOS_DIR", "AIFACTORY_APP_ROOT")


def _stat_key(path: Path) -> tuple[Any, ...]:
    try:
        st = path.stat()
    except OSError:
        return (str(path), None)
    return (str(path), st.st_mtime_ns, st.st_size, st.st_ino)


def _fingerprint(primary_path: Path, fragments: list[Path]) -> tuple[Any, ...]:
    return (
        tuple(_stat_key(fp) for fp in fragments),
        _stat_key(primary_path),
        tuple(os.environ.get(k, "") for k in _ENV_KEYS),
    )


def load_merged_config(primary: str | Path | None = None, *, strict: bool = False) -> dict[str, Any]:
    """
    Load fragments from the resolved fragments directory (see :func:`config_fragments_dir`)
    as ``*.yaml`` in sorted order, then overlay ``primary``.

    If the fragments directory is missing (e.g. minimal test fixtures), only ``primary`` is used.
    The parse is reused while no file changes (mtime, size, inode) and no path variable does;
    every caller gets its own copy, as before.

    A file that exists but cannot be used (unreadable, invalid YAML, top level not a mapping)
    is skipped and logged, so a running process keeps its defaults. With ``strict=True`` it
    raises :class:`ConfigLoadError` instead: a process that is starting should not run on
    defaults the operator did not choose because their overlay failed to parse.
    """
    primary_path = Path(primary) if primary is not None else config_yaml_path()
    frag_dir = config_fragments_dir(primary_path)
    fragments = sorted(frag_dir.glob("*.yaml")) if frag_dir.is_dir() else []
    fingerprint = _fingerprint(primary_path, fragments)
    key = str(primary_path)
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
    if hit is not None and hit[0] == fingerprint:
        merged, problems = hit[1], hit[2]
    else:
        merged, problems = _load_merged_config(primary_path, fragments)
        for problem in problems:
            logger.warning("config file skipped: %s", problem)
        with _CACHE_LOCK:
            _CACHE[key] = (fingerprint, merged, problems)
    if strict and problems:
        raise ConfigLoadError("unusable config file(s): " + "; ".join(problems))
    return copy.deepcopy(merged)


def format_config_read_error(path: Path, exc: Exception) -> str:
    """Keep location metadata only. PyYAML errors can quote lines containing secrets."""
    detail = f"{path}: {type(exc).__name__}"
    mark = getattr(exc, "problem_mark", None)
    if mark is not None:
        detail += f" at line {mark.line + 1}, column {mark.column + 1}"
    elif isinstance(exc, UnicodeDecodeError):
        detail += f" at byte {exc.start}"
    elif isinstance(exc, OSError) and exc.errno is not None:
        detail += f" (errno {exc.errno})"
    return detail.replace("\n", " ").replace("\r", " ")


def _read_mapping(path: Path, problems: list[str]) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        problems.append(format_config_read_error(path, exc))
        return {}
    if data is None:
        return {}
    if not isinstance(data, dict):
        problems.append(f"{path}: top level is {type(data).__name__}, expected a mapping")
        return {}
    return data


def _load_merged_config(primary_path: Path, fragments: list[Path]) -> tuple[dict[str, Any], tuple[str, ...]]:
    merged: dict[str, Any] = {}
    problems: list[str] = []
    for fp in fragments:
        chunk = _read_mapping(fp, problems)
        if chunk:
            merged = deep_merge(merged, chunk)
    if primary_path.exists():
        overlay = _read_mapping(primary_path, problems)
        if overlay:
            merged = deep_merge(merged, overlay)
    return _apply_runtime_path_resolution(merged), tuple(problems)


def _apply_runtime_path_resolution(config: dict[str, Any]) -> dict[str, Any]:
    """Replace ``paths.*`` defaults with ``core.paths`` resolution (env-aware)."""
    paths = config.get("paths")
    if not isinstance(paths, dict):
        return config
    try:
        from core.paths import data_root, git_repos_dir

        root = data_root()
        paths["data_root"] = str(root)
        paths["specs"] = str(root / "specs")
        paths["arch"] = str(root / "arch")
        paths["code"] = str(root / "code")
        paths["bugs"] = str(root / "bugs")
        paths["state"] = str(root / "state")
        paths["logs"] = str(root / "logs")
        paths["telemetry"] = str(root / "telemetry")
        paths["config"] = str(root / "config")
        paths["reports"] = str(root / "reports")
        paths["secrets"] = str(root / "secrets")
        paths["git_repos"] = str(git_repos_dir())
    except Exception as exc:
        import logging

        logging.getLogger(__name__).debug(
            "runtime path resolution skipped",
            exc_info=exc,
        )
    return config
