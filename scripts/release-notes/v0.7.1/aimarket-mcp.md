# aimarket-mcp 0.7.1 — dependency floors with no published advisory

```bash
pip install aimarket-mcp==0.7.1
```

No code or tool definition changed: the only package file that differs from 0.7.0 is the version.

With the ranges of 0.7.0 alone, the lowest installation a resolver could pick held 83 known advisories in seven packages, and package scanners rate the declared range rather than what an install happens to get. One listed GHSA-6q48-6c7w-9gw2 (certifi with the emSign roots) against 0.7.0.

New minimums, each the first release with no advisory in OSV on 18 December 2026: certifi 2026.10.18, anyio 4.14.2, cryptography 50.0.0, httpx2 2.12.0, opentelemetry-api 1.45.2, pyjwt 2.15.0, python-multipart 0.0.31. `httpx` now starts at 0.28.0, because 0.27.1 pulls `sniffio` 0.0.0, which cannot be built. A fresh install already resolved to newer versions, so it does not change. The same floors are in `requirements-mcp.txt`, which the Docker images install.

Checked: the declared ranges resolved at their lowest, at their lowest direct and at their highest versions (and at their lowest on Python 3.10) have no advisory in OSV; 108 tests pass; `scripts/prerelease.py` passes with the newest and with the oldest allowed dependencies, in both protocol eras, with a live federated call.
