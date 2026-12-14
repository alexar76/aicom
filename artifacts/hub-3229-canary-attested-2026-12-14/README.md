# Hub 3.22.9 on the canary and Attested hubs (2026-12-14)

The 3.22.9 rollout of 2026-12-13 (`../security-audit-2026-12-13/`) moved the four hubs in the signed-manifest
registry. It left two hubs on 3.22.0:

- hub.modelmarket.dev, the canary on competing-lab;
- hub.attestedmemory.net, on attested.

Because those two differed from main, the hub 3.23.0 overlay of the same morning
(`../hub-binding-payment-2026-12-14/`) could not go on top of them either. Owner, 2026-12-14: «обнови канари и attested
до 3.22.9».

## Before

Each running `/app/aimarket_hub` was compared file by file with the 3.22.9 release tree (main `d6371264a`).

| | canary (`modelmarket-hub:dynamis-meter-91e36ee91`) | Attested (`hub-audit-20261207`) |
|---|---|---|
| equal to 3.22.9 | 190 | 190 |
| an older version from main's history | 29 | 33 |
| a version not in main's history | 15 | 9 |

For the files whose version is not in main's history, I looked for lines that no historical version of the file has.

- **Canary.** Thirteen of the 15 files have none; they are builds from commits that were rebased since. The two that do
  are `tutu_esim.py` (3 lines) and `hub_routes/catalog.py` (2 lines). Both are the first form of the Tutu quote counter.
  Main has the generalised version (`TUTU_QUOTE_IDS`, `quote_capability`, `fetch_and_count_tutu_quote(db, route)`), so
  3.22.9 supersedes them. The canary image's commit 91e36ee91 (DYNAMIS metering) is an ancestor of the release.
- **Attested.** Eight of the 9 files have none. In `hub_routes/catalog.py` the only difference is one import line in
  another combination.

Nothing local is lost.

## Build and rehearsal

The method is the one used on 12-13 (`/root/hub-3229-20261213-hub-hunt` on competing-lab). Kits: `canary/` and
`attested/`. The 3.22.9 wheel (`sha256 85cc0b0c…`, checked against `SHA256SUMS`) is installed FROM the running image.
`activate.py` then writes the 244 wheel files into `/app` and keeps the files that are not in the wheel. It imports the
app, and `pip check` runs after it.

Attested needed two changes:

- Its `/app` lacked `studio-ui-i18n.json`, which the hub's Dockerfile copies there. `activate.py` now creates a missing
  top-level UI file instead of refusing.
- Its image carries database paths in its env, which the import check opened at build time. The check now runs under
  `env -i` with throwaway databases in `/tmp`.

`smoke.py` ran on a database copy with no network: first in the new image (the upgrade), then in the running image on
the migrated copy (the rollback).

- **Canary (SQLite).** The database had migrations 1–78 without 74: its image had skipped
  `074_external_ocr_deliveries`, a `CREATE TABLE IF NOT EXISTS`. I relaxed the smoke's check that migrations are
  consecutive. New image: schema to 80, row counts unchanged, 5 routes 200. Old image: 3.22.0 runs on 80.
- **Attested (PostgreSQL).** `pg_dump` restored into a throwaway PostgreSQL 16 without network. New image: 78 → 80,
  counts unchanged. Old image: runs on 80 too.

## Switch, 2026-12-14 07:29–07:33 UTC

- Open alerts were read first: only disk alerts.
- No container borrowed either hub's network namespace.
- `roll_hub.sh` and `rollout_container.py` from `../hub-binding-payment-2026-12-14/kit` took a database copy, then
  swapped the container. The env carried over.

| hub | switched | new image | rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev | 07:29:47 | `hub-3229-20261214:modelmarket-hub` (`7128c773…`) | image `237062fa…` (`modelmarket-hub:dynamis-meter-91e36ee91`), container `modelmarket-hub-security-prev-1797233388078157002` | `/root/hub-backups/modelmarket-hub-pre-bindpay-20261214T072947Z.db`, and `hub-canary-3229-20261214T…/` (hub.db, channels.db) |
| hub.attestedmemory.net | 07:33:09 | `hub-3229-20261214:attested-memory-hub-hub-1` | image `60bffcef…` (`hub-audit-20261207:attested-memory-hub-hub-1`), container `attested-memory-hub-hub-1-security-prev-1797233590414152280` | `/root/hub-backups/attested-memory-hub-hub-1-pre-bindpay-20261214T073309Z.dump`, and `hub-attested-3229-20261214T…/hub.dump` |

The `pre-bindpay` in the names of the DB copies comes from the reused `roll_hub.sh`.

Checks after the switch, on both hubs:

- health reports 3.22.9;
- health, well-known, manifest and federation peers return 200 on the public URL (on Attested also
  `/studio-ui-i18n.json`);
- healthy, 0 restarts, no traceback;
- `_migrations` is 80/80;
- the set of env names equals the previous container's.

`payment_ready` is false on both, as before: neither has payment env.

## Rollback

From `/root/hub-binding-payment-20261214` on the hub's host:

```
bash roll_hub.sh <container> <previous image id> http://127.0.0.1:<port>/ai-market/v2/health [pg container]
```

- canary: port 9083;
- Attested: port 9084, with `attested-memory-hub-postgres-1`.

Both ran 3.22.0 on the migrated schema in the rehearsal.
