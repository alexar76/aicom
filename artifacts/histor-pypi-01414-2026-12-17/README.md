# HISTOR 0.14.14 prepared for PyPI and the MCP registry, 2026-12-17

**Superseded the same day:** the owner chose to fix the lint findings first («Чини, 0.14.15»). 0.14.14 is not to be
uploaded; see `artifacts/histor-pypi-01415-2026-12-17/`.

Owner: «Готовь HISTOR». Nothing is published by this record: the PyPI upload and the registry entry are the owner's
steps (PyPI token, `alexar76` GitHub login). Times are UTC.

## What was behind

| Place | Before | Main |
|---|---|---|
| PyPI `aimarket-histor` | 0.14.4 (10 December) | 0.14.14 |
| MCP registry `io.github.alexar76/histor` | 0.14.1 | `server.json` said 0.14.7 |
| GitHub mirror `alexar76/histor` | 0.14.14 with the scanner on WARDEN 0.43.5 | same |
| Production | 0.14.14, scanner on WARDEN 0.43.5 since 05:58 | same |

## What changed in main (`3bf757e42`)

- `histor/server.json`: version 0.14.7 → 0.14.14 in both places. The description's "88k+ servers" (written on
  29 October) → "120k+ servers": `/api/v1/stats` gave 125,102 servers at 12:35.
- `histor/CHANGELOG.md`: the entry about the scanner on WARDEN 0.43.5 moved from "Unreleased" under 0.14.14, because
  the package published under that number vendors it.
- The version was not raised. 0.14.14 was never on PyPI, and production and the mirror already show 0.14.14 with this
  scanner. No code file changed.

## Checks

- `mcp-publisher validate` 1.8.9 against the live registry: `server.json` is valid. `scripts/check_manifest_version.py`
  says "declares 0.14.14 but pypi serves 0.14.4", which is the expected state until the upload; the registry step
  comes after PyPI.
- The README carries `mcp-name: io.github.alexar76/histor`, and so does the wheel's METADATA: the registry reads it
  from PyPI to accept the package.
- Trial build with `./scripts/publish_pypi.sh aimarket-histor --dry-run` in a separate clean checkout of that change (same tree for `histor/` and `scripts/` as `3bf757e42`)
  (`dry-run-gates.txt`): freshness gate, `twine check --strict` and the secret gate passed; nothing was uploaded.
  Hashes in `SHA256SUMS`.
- Every file of both archives was compared with the commit (`package-vs-commit.txt`): wheel 85 of 85 equal, source
  archive 512 of 512 equal. The source archive holds `scanner/vendor/aimarket-warden-0.43.5.tgz` and no 0.39.0.
- The wheel against production: the 85 files of `/app/histor` in the running container
  (`sha256:2f76be25…`) have the same hashes as the wheel's sources.
- The wheel installed into an empty Python 3.12 environment: `histor.__version__` is 0.14.14. The registry's command
  `aimarket-histor` (stdio) answers `initialize` as `histor 0.14.14`, lists `histor_changes`, `histor_check`,
  `histor_server`, and `histor_check` for `https://modelmarket.dev/tools/mcp/security` returns a `histor.check/v1`
  answer from the public log.
- Tests in the worktree (`test-summaries.txt`): scanner 5 of 5 and the build check (`4f02cb19…`); unit tests
  1920 passed, 405 skipped; integration 6 passed, 6 skipped (the skipped ones need Postgres).

## Found: CI of the GitHub mirror is red since 14 December

`github-ci-runs.txt`. The `CI` workflow of `alexar76/histor` failed on 14 and 17 December at the step
`ruff check .`, so the tests after it did not run there. The five findings (`ruff-findings.txt`) are import order in
`histor/lineage.py` (0.14.8), `histor/signed_revisions.py` (0.14.10) and `deploy/histor_offhost_backup.py`, and two
`datetime.UTC` aliases in the last file. Not fixed here: two of the files are package code, so a fix makes the package
differ from what production runs and needs its own version.

## Not checked

- An install from PyPI itself and PyPI's hashes: after the upload.
- The registry's own acceptance (`mcp-publisher publish`): it needs the GitHub login.
- Postgres integration tests (skipped locally; CI stops before them).
