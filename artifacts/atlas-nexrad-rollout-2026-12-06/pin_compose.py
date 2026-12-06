#!/usr/bin/env python3
"""Pin the NEXRAD release in the active ATLAS Compose file and save its rollback bytes."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path


COMPOSE = Path("/root/claudecode/aicom/atlas/docker-compose.yml")
ENV_FILE = Path("/root/claudecode/aicom/.env")
ARCHIVE_SETTINGS = {
    "ATLAS_STATUS_ARCHIVE_DB_PATH": "/data/status-archive.sqlite3",
    "ATLAS_STATUS_ARCHIVE_DAYS": "730",
    "ATLAS_STATUS_ARCHIVE_MAX_ROWS": "0",
}
BEFORE = "atlas-docker-compose.yml.before"
AFTER = "atlas-docker-compose.yml.after"


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _block(lines: list[str], name: str, indent: int, start: int, stop: int) -> tuple[int, int]:
    header = re.compile(rf"^ {{{indent}}}{re.escape(name)}:[ \t]*(?:#.*)?$")
    matches = [i for i in range(start, stop) if header.fullmatch(lines[i].rstrip("\r\n"))]
    if len(matches) != 1:
        raise RuntimeError(f"Expected a single {name} mapping in the ATLAS Compose file")
    begin = matches[0]
    for i in range(begin + 1, stop):
        stripped = lines[i].lstrip()
        if stripped and not stripped.startswith("#") and len(lines[i]) - len(stripped) <= indent:
            return begin + 1, i
    return begin + 1, stop


def _set_fields(
    lines: list[str], fields: dict[str, str], indent: int, start: int, stop: int,
) -> None:
    newline = "\r\n" if lines[start - 1].endswith("\r\n") else "\n"
    missing = []
    for key, value in fields.items():
        prefix = " " * indent + key + ":"
        matches = [i for i in range(start, stop) if lines[i].startswith(prefix)]
        if len(matches) > 1:
            raise RuntimeError(f"Duplicate {key} in the ATLAS Compose file")
        replacement = f"{prefix} {json.dumps(value)}"
        if matches:
            i = matches[0]
            comment = re.search(r"[ \t]+#[^\r\n]*", lines[i])
            lines[i] = replacement + (comment.group() if comment else "") + newline
        else:
            missing.append(replacement + newline)
    lines[start:start] = missing


def _updated(original: bytes, image: str) -> bytes:
    lines = original.decode("utf-8").splitlines(keepends=True)
    services_start, services_stop = _block(lines, "services", 0, 0, len(lines))
    atlas_start, atlas_stop = _block(lines, "atlas", 2, services_start, services_stop)
    original_length = len(lines)
    _set_fields(lines, {"image": image}, 4, atlas_start, atlas_stop)
    env_start, env_stop = _block(lines, "environment", 4, atlas_start, atlas_stop + len(lines) - original_length)
    _set_fields(lines, ARCHIVE_SETTINGS, 6, env_start, env_stop)
    return "".join(lines).encode("utf-8")


def _render(path: Path) -> dict:
    try:
        result = subprocess.run(
            ["docker", "compose", "--project-directory", str(COMPOSE.parent),
             "--env-file", str(ENV_FILE), "-f", str(path), "config", "--format", "json"],
            capture_output=True, timeout=30, check=False,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    # Both streams may contain the resolved service environment, even on failure.
    raise RuntimeError(f"ATLAS Compose could not validate {path.name} (output withheld)")


def _remember(path: Path, data: bytes) -> None:
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if path.read_bytes() != data:
            raise RuntimeError(f"Existing rollout record differs: {path.name}") from None
        return
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def _stage(kit: Path, data: bytes):
    live = COMPOSE.lstat()
    if not stat.S_ISREG(live.st_mode) or live.st_dev != kit.stat().st_dev:
        raise RuntimeError("ATLAS Compose must be a regular file on the same filesystem as the kit")
    fd, name = tempfile.mkstemp(prefix=".atlas-compose-", suffix=".yml", dir=kit)
    path = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            current = os.fstat(stream.fileno())
            if (current.st_uid, current.st_gid) != (live.st_uid, live.st_gid):
                os.fchown(stream.fileno(), live.st_uid, live.st_gid)
            os.fchmod(stream.fileno(), stat.S_IMODE(live.st_mode))
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        yield path
    finally:
        path.unlink(missing_ok=True)


def _replace(candidate: Path, expected: bytes) -> None:
    updated = candidate.read_bytes()
    # The protected checkout keeps the original inode. The private kit has both versions.
    with COMPOSE.open("r+b") as live:
        fcntl.flock(live, fcntl.LOCK_EX)
        if live.read() != expected:
            raise RuntimeError("ATLAS Compose changed during the rollout; no file was overwritten")
        try:
            live.seek(0)
            live.write(updated)
            live.truncate()
            live.flush()
            os.fsync(live.fileno())
        except BaseException:
            live.seek(0)
            live.write(expected)
            live.truncate()
            live.flush()
            os.fsync(live.fileno())
            raise


def pin_compose(kit: Path, image: str, expected_digest: str) -> dict:
    """Verify the inspected baseline SHA-256, then edit only the image and archive settings."""
    kit = kit.resolve(strict=True)
    original = COMPOSE.read_bytes()
    if _digest(original) != expected_digest:
        raise RuntimeError("ATLAS Compose does not match the inspected baseline SHA-256")
    updated = _updated(original, image)

    expected = _render(COMPOSE)
    atlas = expected["services"]["atlas"]
    atlas["image"] = image
    atlas["environment"].update(ARCHIVE_SETTINGS)
    with _stage(kit, updated) as candidate:
        if _render(candidate) != expected:
            raise RuntimeError("Candidate Compose changed unrelated settings")
        _remember(kit / BEFORE, original)
        _remember(kit / AFTER, updated)
        _replace(candidate, original)
    try:
        if _render(COMPOSE) != expected:
            raise RuntimeError("Installed Compose does not match the validated candidate")
    except BaseException:
        restore_compose(kit)
        raise
    return {"image": image, "before_sha256": expected_digest, "after_sha256": _digest(updated),
            "archive_settings": ARCHIVE_SETTINGS, "backup": str(kit / BEFORE)}


def restore_compose(kit: Path) -> None:
    """Restore the original bytes if the live file is still the pin this kit installed."""
    kit = kit.resolve(strict=True)
    original = (kit / BEFORE).read_bytes()
    current = COMPOSE.read_bytes()
    if current == original:
        return
    if current != (kit / AFTER).read_bytes():
        raise RuntimeError("ATLAS Compose changed after pinning; rollback would overwrite another edit")
    with _stage(kit, original) as candidate:
        _replace(candidate, current)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    pin = modes.add_parser("pin")
    pin.add_argument("--kit", type=Path, required=True)
    pin.add_argument("--image", required=True)
    pin.add_argument("--expected-digest", required=True)
    restore = modes.add_parser("restore")
    restore.add_argument("--kit", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "pin":
        print(json.dumps(pin_compose(args.kit, args.image, args.expected_digest)))
    else:
        restore_compose(args.kit)


if __name__ == "__main__":
    main()
