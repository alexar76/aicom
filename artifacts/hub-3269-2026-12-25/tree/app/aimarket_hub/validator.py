"""JSON Schema validation for capability manifests.

Validates incoming manifests from peer hubs against the protocol schemas.
Rejects manifests that don't conform, protecting the index from garbage.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

try:
    import jsonschema

    _HAS_JSONSCHEMA = True
except ImportError:
    _HAS_JSONSCHEMA = False


def _schema_dir() -> Path:
    env = os.environ.get("AIMARKET_SCHEMA_DIR", "").strip()
    if env:
        return Path(env)
    # Repo layout: aicom/aimarket-protocol/schemas
    repo = Path(__file__).resolve().parent.parent.parent / "aimarket-protocol" / "schemas"
    if repo.is_dir():
        return repo
    # Docker: /app/aimarket-protocol/schemas
    return Path("/app/aimarket-protocol/schemas")


_SCHEMA_DIR = _schema_dir()
logger = logging.getLogger(__name__)


_missing_logged: set[str] = set()


def _load_schema(name: str) -> dict[str, Any] | None:
    path = _SCHEMA_DIR / name
    if not path.exists():
        # Said once per file. It used to be silent, and validation then fell back to a
        # check of three top-level members with nothing anywhere to say so.
        if name not in _missing_logged:
            _missing_logged.add(name)
            logger.warning(
                "protocol schema %s is not at %s: peer documents get the basic check only. "
                "Set AIMARKET_SCHEMA_DIR to the aimarket-protocol/schemas folder.", name, _SCHEMA_DIR,
            )
        return None
    return json.loads(path.read_text())


def validate_well_known(data: dict[str, Any]) -> list[str]:
    """Validate a .well-known/ai-market.json response. Returns list of errors (empty = valid)."""
    schema = _load_schema("well-known.json")
    if not schema or not _HAS_JSONSCHEMA:
        return _basic_well_known_check(data)
    return _validate(schema, data)


def validate_manifest(data: dict[str, Any]) -> list[str]:
    """Validate a capability manifest. Returns list of errors (empty = valid)."""
    schema = _load_schema("manifest.json")
    if not schema or not _HAS_JSONSCHEMA:
        return _basic_manifest_check(data)
    return _validate(schema, data)


def validate_receipt(data: dict[str, Any]) -> list[str]:
    """Validate a receipt. Returns list of errors (empty = valid)."""
    schema = _load_schema("receipt.json")
    if not schema or not _HAS_JSONSCHEMA:
        return []
    return _validate(schema, data)


def _validate(schema: dict[str, Any], data: dict[str, Any]) -> list[str]:
    from referencing import Registry
    from referencing.exceptions import Unresolvable

    errors: list[str] = []
    validator_cls = jsonschema.validators.validator_for(schema)
    # RefResolver.from_schema alone still permits remote retrieval. All schemas
    # used here must carry their own definitions; validation is an offline task.
    try:
        for err in validator_cls(schema, registry=Registry()).iter_errors(data):
            errors.append(err.message)
    except Unresolvable:
        errors.append("schema reference is not embedded")
    return errors


def _basic_well_known_check(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(data.get("name"), str):
        errors.append("name is required")
    if not isinstance(data.get("manifest_url"), str):
        errors.append("manifest_url is required")
    return errors


def _basic_manifest_check(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(data.get("protocol_version"), str):
        errors.append("protocol_version is required")
    if not isinstance(data.get("tools"), list):
        errors.append("tools array is required")
    sig = data.get("signature")
    # A bare string is the compact form (spec §7.3.2.1); whether it verifies is checked elsewhere.
    if not isinstance(sig, dict) and not (isinstance(sig, str) and sig.strip()):
        errors.append("signature is required")
    return errors
