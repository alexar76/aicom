# HISTOR 0.14.15: lint fix, prepared for PyPI and the MCP registry, 2026-12-17

Owner: «Чини, 0.14.15». This replaces the preparation of 0.14.14 made earlier the same day
(`artifacts/histor-pypi-01414-2026-12-17/`): that version is not to be uploaded. Nothing is published and production
is not switched by this record. Times are UTC.

## Why a new version

The `CI` workflow of the GitHub repository `alexar76/histor` failed on 14 and 17 December at `ruff check .`, before
its tests. Five findings: import order in `histor/lineage.py`, `histor/signed_revisions.py` and
`deploy/histor_offhost_backup.py`, and two `datetime.UTC` aliases in that script. Two of the files are package code and
production runs them as 0.14.14, so the fixed package gets its own number.

## What changed (`lint-fix.diff`)

- `histor/lineage.py`, `histor/signed_revisions.py`: one import line moved in each. Same names from the same modules.
- `deploy/histor_offhost_backup.py`: imports sorted; `timezone.utc` → `datetime.UTC`. The HISTOR host has
  Python 3.12.3. The copy installed there (`/usr/local/sbin/histor-offhost-backup`, 10 December) was not touched.
- Version 0.14.15 in `pyproject.toml`, `histor/__init__.py`, `server.json` (both places), `uv.lock`; changelog entry.

## Checks

- `ruff check .`: all checks passed. Unit tests 1920 passed, 405 skipped; integration 6 passed, 6 skipped (they need
  Postgres); scanner 5 of 5 and the build check `4f02cb19…` (`test-summaries.txt`). Same counts as on 0.14.14.
- Trial build with `./scripts/publish_pypi.sh aimarket-histor --dry-run` in a separate clean checkout of the commit:
  freshness gate, `twine check --strict` and the secret gate passed, nothing uploaded (`dry-run-gates.txt`,
  `SHA256SUMS`).
- Every file of both archives equals the commit: wheel 85 of 85, source archive 512 of 512
  (`package-vs-commit-and-production.txt`). The source archive holds `scanner/vendor/aimarket-warden-0.43.5.tgz`.
- The wheel against the production container (`/app/histor`, 85 files): 82 files have the same hashes; the three that
  differ are `__init__.py` (the version), `lineage.py` and `signed_revisions.py` (the moved import lines).
- The wheel installed into an empty Python 3.12 environment imports both changed modules, reports 0.14.15, and the
  registry's command `aimarket-histor` answers over stdio as `histor 0.14.15` with `histor_changes`, `histor_check`,
  `histor_server`; `histor_check` for `https://modelmarket.dev/tools/mcp/security` returned a live answer at 16:35.
- `mcp-publisher validate` 1.8.9: `server.json` is valid against the live registry. The version check will pass once
  0.14.15 is on PyPI.

## Production

Production keeps running 0.14.14 (image `sha256:2f76be25…`). It differs from main by the version string and the two
moved import lines. MOMUS is bound to that image and to the scanner build inside it; neither changes, so no MOMUS run
is needed for this. The next HISTOR switch, whenever there is a reason for one, carries 0.14.15 and goes through the
usual candidate, authorize and rebind steps.

## Published on PyPI, checked 2026-12-17 16:43

The owner uploaded 0.14.15 at 16:41:26 (wheel) and 16:41:32 (source archive), PyPI's time. 0.14.14 was not uploaded.

- PyPI's sha256 of both files, and the sha256 of the downloaded bytes, equal `SHA256SUMS` of the trial build.
- Downloaded from PyPI and compared with main `98d83fe6a`: wheel 85 of 85 files equal, source archive 512 of 512.
- `aimarket-histor==0.14.15` installed from PyPI without a cache into an empty Python 3.12 environment reports
  0.14.15; `aimarket-histor` over stdio answers as `histor 0.14.15` with the three tools and a live `histor_check`
  answer (16:42:49); `uvx --from aimarket-histor==0.14.15 aimarket-histor` answers `initialize` the same way.
- The description on PyPI carries `mcp-name: io.github.alexar76/histor`, and `scripts/check_manifest_version.py`
  now passes for `histor/server.json`, so the registry step can go.
- The project-level JSON of PyPI still said 0.14.4 two minutes after the upload (CDN cache); the version page and the
  file index show 0.14.15.

Still open: the registry entries (`histor`, `warden`), the mirror of `histor`, and GitHub's CI after it.

## Not checked

- The CI on GitHub itself: it runs after the next mirror of `histor`.
- An install from PyPI and PyPI's hashes; the registry's acceptance. Both follow the owner's upload.
- Postgres integration tests locally (skipped); GitHub's CI runs them once it gets past the lint step.
