# aimarket-mcp 0.7.1 prepared · 18 December 2026 UTC

Owner, 18 December: «Готовь 0.7.1», after the outside-signals review found a rating site listing GHSA-6q48-6c7w-9gw2 against 0.7.0. Prepared and checked; nothing is published.

## Why

The advisory is about `certifi` (emSign roots with compromised intermediate keys), fixed in 2026.10.18. `aimarket-mcp` does not name `certifi`; it comes through `httpx`. Everything we run is on 2026.10.19 or newer (all 16 lock files in the monorepo, the hub and HISTOR containers, checked 18 December). Scanners rate the range a package declares. With 0.7.0's ranges the lowest installation a resolver could pick held 83 advisories in seven packages: anyio, cryptography, httpx2, opentelemetry-api, pyjwt, python-multipart, zipp.

## What changed

Main f8e94b922: floors in `pyproject.toml` and `requirements-mcp.txt`, version 0.7.1 in `pyproject.toml`, `aimarket_mcp/__init__.py` and `server.json` (both fields), a changelog entry. Floors, each the first release with no advisory in OSV on 18 December: certifi 2026.10.18, anyio 4.14.2, cryptography 50.0.0, httpx2 2.12.0, opentelemetry-api 1.45.2, pyjwt 2.15.0, python-multipart 0.0.31, and httpx 0.28.0 (0.27.1 pulls sniffio 0.0.0, which has no project file and cannot be built). zipp needs no floor: with the opentelemetry floor nothing pulls it in.

Release text for the GitHub tag: `scripts/release-notes/v0.7.1/aimarket-mcp.md`.

## Checks

| Check | Result |
|---|---|
| Declared ranges resolved by uv at lowest, lowest-direct and highest (Python 3.12), and at lowest on 3.10, each set queried in OSV | 0 advisories in each (32, 31, 31, 33 packages) |
| `python -m pytest` in `aimarket-mcp` | 108 passed, 1 skipped |
| `scripts/prerelease.py`: build, twine check, clean installs with the newest and the oldest allowed dependencies, both protocol eras over stdio, a live federated call | all checks OK, "0.7.1 is safe to publish" |
| `scripts/publish_pypi.sh aimarket-mcp --dry-run` from a clean detached checkout of main f8e94b922 | build, twine check and secret gate OK |
| The trial wheel and source archive against the commit | 6 of 6 and 18 of 18 files equal |
| The trial wheel against 0.7.0 on PyPI | only `aimarket_mcp/__init__.py` differs (the version) |

Trial build sha256: wheel `de67075dc5c98221…`, source archive `8cb32da164147e71…`. The build from the owner's clean checkout should give the same files; the archives' own hashes can differ by build time.

## Left to people

Colleague's tasks, section 227: PyPI (owner's token), the registry entry `io.github.alexar76/aimarket-mcp` (owner's sign-in), the GitHub mirror and tag v0.7.1.
