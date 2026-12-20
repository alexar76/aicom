# ATLAS 0.5.3 rollout, 2026-12-19

Owner: «выложи ATLAS 0.5.3 на сервер». Change: main `5e1319131` (worktree `fb1850972`), keys are recognised only by
their PBKDF2 fingerprint; the SHA-256 lookup of 0.5.2 is gone (CodeQL alexar76/atlas #3–#5).

## Before the roll

- Host factory-vps, container `atlas-atlas-1`, image `atlas-open-eu-20261219:pack` (rolled earlier the same day by
  another session), compose `/root/claudecode/aicom/atlas/docker-compose.yml` + `/root/atlas052-20261213/compose-atlas-release.yml`.
- `docker diff` showed no changes inside the container outside the data volume.
- Every `/app/atlas/**/*.py` in the container was hashed against main: all equal except `credits.py` and `__init__.py`
  (the two files of this change). The image also carries macOS `._*` AppleDouble files from an earlier build; they are
  not imported and were left as they are.

## Roll

- Overlay build dir `/root/atlas053-20261219`: `FROM atlas-open-eu-20261219:pack`, `COPY` of the two files from
  `git archive main`, image `atlas-053-pbkdf2-only-20261219:pack`.
- Compose override: image line changed; copy of the previous file `compose-atlas-release.yml.before` in the build dir.
- `docker compose -f docker-compose.yml -f /root/atlas052-20261213/compose-atlas-release.yml up -d --no-deps atlas`
  at 21:00:00 UTC (container StartedAt).

## Checked after

- Container healthy, `atlas.__version__` = 0.5.3; `/health`, `/ready`, `/api/v1/layers`, `/api/v1/snapshot`,
  `/api/v1/monitor` answer 200 on https://atlas.modelmarket.dev.
- `GET /ai-market/v2/accounts/me` with an unknown key answers 404 `no active credit account for this key`.
- Not tested: a paid call with a real key (no key of ours exists; creating an account would write to the prod ledger).

## Effect

The five accounts in the ledger (all from 2026-09-12, SHA-256 fingerprints: cite-desk tideline, solrecord, seamark,
emberline, verify-low-balance-warning) no longer resolve. The ledger file was unchanged since 2026-09-12 and no
container on factory-vps or attested holds an `atls_` key.

## Rollback

Put `image: "atlas-open-eu-20261219:pack"` back into `/root/atlas052-20261213/compose-atlas-release.yml`
(or copy `/root/atlas053-20261219/compose-atlas-release.yml.before` over it) and rerun the same `up -d --no-deps atlas`.
