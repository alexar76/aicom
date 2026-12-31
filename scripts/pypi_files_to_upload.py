#!/usr/bin/env python3
"""Which of the built files does PyPI still need? Prints their paths, one per line; publish_pypi.sh uploads those.

    pypi_files_to_upload.py INDEX dist/name-1.0-py3-none-any.whl dist/name-1.0.tar.gz     (INDEX: https://pypi.org)

An upload is two files, and the first can arrive without the second. The next run then stopped on the first one with a
bare "400 Bad Request": a rebuilt archive has other timestamps, so PyPI sees another file under a taken name
(aimarket-mcp 0.7.2, 2026-12-27). A file that is already there with the same contents is left out here. One that is
there with OTHER contents stops the upload: a published version cannot be replaced, it needs a new number.

Exit 0: the list is printed, empty when everything is on PyPI. Exit 1: a published file differs. Exit 2: PyPI did not
answer, or the files are not one release.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

TIMEOUT = 60


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "aicom-publish"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def contents(filename: str, data: bytes) -> dict[str, str]:
    """Member name -> SHA-256. Timestamps, owners and compression are not part of it."""
    if filename.endswith(".whl"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return {n: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist() if not n.endswith("/")}
    found = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if member.isfile():
                found[member.name] = hashlib.sha256(archive.extractfile(member).read()).hexdigest()
            elif not member.isdir():
                found[member.name] = f"link:{member.linkname}"
    return found


def release_of(filename: str) -> tuple[str, str]:
    stem = filename[: -len(".tar.gz")] if filename.endswith(".tar.gz") else filename
    name, version = stem.split("-")[:2]
    return re.sub(r"[-_.]+", "-", name).lower(), version


def published(index: str, name: str, version: str) -> dict[str, str]:
    """Filename -> download address for this version; empty when the version does not exist yet."""
    try:
        release = json.loads(fetch(f"{index.rstrip('/')}/pypi/{name}/{version}/json"))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise
    return {entry["filename"]: entry["url"] for entry in release.get("urls", [])}


def main(argv: list[str]) -> int:
    index, files = argv[0], [Path(a) for a in argv[1:]]
    try:
        releases = {release_of(f.name) for f in files}
        if len(releases) != 1:
            print(f"error: not one release: {sorted(f.name for f in files)}", file=sys.stderr)
            return 2
        there = published(index, *releases.pop())
        missing = []
        for file in files:
            if file.name not in there:
                missing.append(file)
                continue
            mine, theirs = contents(file.name, file.read_bytes()), contents(file.name, fetch(there[file.name]))
            if mine != theirs:
                changed = sorted(n for n in mine.keys() | theirs.keys() if mine.get(n) != theirs.get(n))
                print(f"error: {file.name} is on PyPI with other contents: {', '.join(changed[:8])}", file=sys.stderr)
                print("       A published version cannot be replaced. Bump 'version' in pyproject.toml.", file=sys.stderr)
                return 1
            print(f"already on PyPI with the same contents: {file.name}", file=sys.stderr)
    except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
        print(f"error: could not compare with {index}: {error}", file=sys.stderr)
        return 2
    print("\n".join(str(f) for f in missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
