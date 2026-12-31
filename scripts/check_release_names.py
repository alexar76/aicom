#!/usr/bin/env python3
"""Refuse a release archive whose member NAMES must never ship (the name half of the release secret gate).

    python3 -I check_release_names.py [--skip-bundled] ARCHIVE [ARCHIVE ...]

The content half is verify_distribution_secrets.py (keys found by what they are). This half is the path rule that
scripts/publish_pypi.sh applies with grep, in Python so the same rule runs in a mirror's GitHub Actions release
job, where the monorepo's scripts are not present. Copies live in <project>/.github/release-gate/ of warden, argus
and histor; scripts/check_release_mirror.py fails while a copy differs from this file.

Refused: anything under a data/ directory, *signing_key* names (except the exact storage helper
_signing_key_storage.py outside data/), .env and its local/production variants (.env.example ships), *.pem
(unless every PEM block in it is a PUBLIC KEY and the word PRIVATE does not occur), *.key, id_rsa*, *.sqlite and
*.sqlite3, and any member that is absolute or climbs out with "..". Works on wheels, sdists and npm tarballs.

--skip-bundled leaves out package/node_modules/ of an npm tarball: ARGUS bundles @x402/* (bundleDependencies) with
their dependency tree, which holds paths such as viem's utils/data/. Those files come from the npm registry by the
lockfile's integrity hashes, not from our tree; everything else in the tarball is still checked.
"""

from __future__ import annotations

import re
import sys
import tarfile
import zipfile
from pathlib import Path

BAD = re.compile(
    r"(^|/)(data)/|_signing_key|signing_key$|(^|/)\.env$"
    r"|(^|/)\.env\.(local|prod|production|development|dev|secret|private)($|\.)"
    r"|\.pem$|\.key$|(^|/)id_rsa|\.sqlite3?$",
    re.IGNORECASE,
)
ESCAPES = re.compile(r"(^|/)\.\.(/|$)|^/")
STORAGE_HELPER = re.compile(r"(^|/)_signing_key_storage\.py$")
MAX_PEM_BYTES = 1_048_576


def _members(path: Path) -> list[tuple[str, bytes]]:
    """Every file member's name, with the first MAX_PEM_BYTES of its body when it is a .pem (else b"")."""
    out: list[tuple[str, bytes]] = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if not info.is_dir():
                    pem = info.filename.lower().endswith(".pem")
                    out.append((info.filename, archive.read(info)[:MAX_PEM_BYTES] if pem else b""))
        return out
    with tarfile.open(path, "r:*") as archive:
        for member in archive.getmembers():
            if member.isdir():
                continue
            body = b""
            if member.name.lower().endswith(".pem"):
                stream = archive.extractfile(member)
                if stream is not None:
                    with stream:
                        body = stream.read(MAX_PEM_BYTES)
            out.append((member.name, body))
    return out


def _public_pem_only(body: bytes) -> bool:
    text = body.decode("utf-8", "replace")
    begins = [line for line in text.splitlines() if line.startswith("-----BEGIN ")]
    return bool(begins) and all(line == "-----BEGIN PUBLIC KEY-----" for line in begins) and "PRIVATE" not in text.upper()


BUNDLED = "package/node_modules/"


def check(path: Path, skip_bundled: bool = False) -> list[str]:
    hits = []
    for name, body in _members(path):
        if skip_bundled and name.startswith(BUNDLED):
            continue
        if ESCAPES.search(name):
            hits.append(f"{name}: escapes the archive root")
            continue
        if not BAD.search(name):
            continue
        if STORAGE_HELPER.search(name) and not re.search(r"(^|/)data/", name, re.IGNORECASE):
            continue
        if name.lower().endswith(".pem") and _public_pem_only(body):
            continue
        hits.append(name)
    return hits


def main(argv: list[str]) -> int:
    skip_bundled = "--skip-bundled" in argv
    argv = [a for a in argv if a != "--skip-bundled"]
    if not argv:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    failed = False
    for arg in argv:
        hits = check(Path(arg), skip_bundled)
        if hits:
            failed = True
            print(f"{arg}: refused, these members must never ship:", file=sys.stderr)
            for hit in hits:
                print(f"  {hit}", file=sys.stderr)
        else:
            print(f"OK {Path(arg).name}: no forbidden member names")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
