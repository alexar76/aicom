# Security audit of 2026-12-02: rollout of the remaining fixes — 2026-12-02, 20:37–21:05 UTC

Owner: «выкатывай остальное на прод». The fixes are in aicom main 03a82b9eb and f613aa810; HISTOR went out earlier the
same day (`../histor-check-no-event-2026-12-02/`, `../histor-inspect-index-restore-2026-12-02/`). Open alerts read
first: only "the disk of attested is filling up" (open 20 h, 93 % used) and the recurring oracle disk alert. No new
alert between 20:30 and 21:07 UTC.

Method, the same for every container: `kit/build.sh` builds an image FROM the one the container runs plus the changed
files, and refuses when a running file is not the version the change was made from or when the container holds files
its image lacks; a smoke script runs in the new image (must pass) and in the running one (must fail); then
`kit/rollout_container.py` swaps the container, carrying env, volumes and networks over, and restores the previous
container if a health URL does not answer. Server folder on each host: `/root/audit2-fixes-20261202`.

## What was switched (server UTC)

| service | host, container | new image | switched | previous image (rollback) |
|---|---|---|---|---|
| ATLAS | factory-vps `atlas-atlas-1` | `aicom-security:atlas-skus-2a7fed1fb-audit2-20261202` | started 20:37:56, healthy 20:38 | `aicom-security:atlas-skus-2a7fed1fb` |
| GAIA | attested `gaia-gaia-backend-1` | `aicom-security:gaia-pack-f7ec7cf26-audit2-20261202` | started 20:45:19, answering 20:47:40 (second attempt) | `aicom-security:gaia-pack-f7ec7cf26` |
| Metis | skopos-vps `metis` | `aicom-model-usage:metis-20261122-v1-audit2-20261202` | started 20:50:33 | `aicom-model-usage:metis-20261122-v1` |
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | `audit2-20261202:modelmarket-hub` | started 20:54:18 | `audit2-base-20261202:modelmarket-hub` (the id 6a311732 it ran) |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | `audit2-20261202:signal-hunt-hub-1` | started 20:54:45 | `audit-20261202:signal-hunt-hub-1` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | `audit2-20261202:modelmarket-hub-uni` | started 20:55:39 | `audit-20261202:modelmarket-hub-uni` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | `audit2-20261202:attested-memory-hub-hub-1` | started 20:56:20 | `audit-20261202:attested-memory-hub-hub-1` |
| modelmarket.dev | factory-vps `modelmarket-hub` (+ THEMIS) | `audit2-20261202:modelmarket-hub` | started 20:59:04, right after the 20:59:00 payout run, borrower = themis | `argus-dispatch:hub-20261202` |
| independentai.network/hub | indep `independentai-hub.service` | venv `/opt/independentai/venvs/hub-audit2-20261202`, drop-in `zzz-audit2-20261202.conf` | 21:01:26 | `./indep_audit2.sh rollback` (venv `hub-audit-20261202-1e74Dx`) |
| Factory | factory-vps `aicom-app-1` | `aicom-security:aicom-app-1-audit2-20261202` | started 21:04:16 | `audit2-base-20261202:aicom-app-1` (the id 30470496 it ran) |

Rollback of a container: roll it onto its previous image with the same tool, for example
`cd /root/audit2-fixes-20261202 && ROLLOUT_HEALTH_TIMEOUT=480 python3 rollout_container.py gaia-gaia-backend-1 --image aicom-security:gaia-pack-f7ec7cf26 --health http://127.0.0.1:9320/health`
(the apex hub: `./roll_apex.sh argus-dispatch:hub-20261202`). The stopped previous containers are kept as
`<name>-security-prev-<stamp>`; their names are in `logs/`. This tool has no `--rollback` option, whatever an earlier
record says. Hub database copies taken before each hub roll: `/root/hub-backups/*-pre-audit2-20261202T*`.

Compose pins updated in place, with the file as it was kept in the server folder: ATLAS
(`/root/claudecode/aicom/atlas/docker-compose.yml`), GAIA (`/root/aicom/gaia/docker-compose.om-selfhost.yml`). The hub
pins were not touched: they have named November images since before this rollout. The factory has no image pin.

## What each one changes, and what was checked live

- **ATLAS** (`atlas/main.py`). Anonymous `GET /api/v1/monitor`: `Cache-Control: public, max-age=5…` with
  `Vary: …, Authorization, X-Atlas-Token, X-Atlas-Watchbox-Token`. The same with `X-Atlas-Token` or a bearer, and a
  `POST /api/v1/viewport`: `private, no-store`. Public URL gives the same.
- **GAIA** (`gaia/app.py`, `gaia/devices/feeder.py`). `/v1/verify` without a token and with a wrong one: 401; with the
  service's own token (read inside the container, not printed): 200. `/sim/*`: 404. Env carried over
  (`AIFACTORY_PROD` is 1, `GAIA_VERIFY_TOKEN` set). Per-device feeder tokens are an operator setting
  (`GAIA_FEEDER_TOKEN__<DEVICE>`); none is set, so the shared token still writes all three devices.
- **Metis** (`metis/models/provider.py`). Health 200 on the fixed address and the public URL, protected route without
  a key 401. No real request had arrived by 21:07.
- **Hubs** (`sandbox_trials.py` on all six; `hub_routes/invoke_parts/local_delivery.py` on the apex only — on the
  other five that file is a variant of the morning rollout, not the main version, and the first file alone closes
  the production path). Health, search and agent card 200; THEMIS healthy in the new apex container; the payout run
  after the apex roll: success.
- **Factory** (`security/prod_startup_guard.py`; `web/backend/api/support_chat.py` = the running version of
  2026-10-08 plus the 22 lines of the ceiling, `kit/factory/support_chat.running-version.py` is the file it was made
  from). API and site 200, workers up, ceiling reads 300 an hour. Before the switch the new guard was evaluated
  inside the live container: no new issue. `run-compose.sh` is not on the host: its copy lives in the guarded tree
  `/root/claudecode/aicom` and changes nothing until someone starts the stack with `AIFACTORY_DIND=rootless`.

Final sweep 21:06 UTC: every container on its new image, file hashes as expected, restarts 0, no 5xx since the
switches, no traceback except the two in ATLAS described below.

## What went wrong

1. **GAIA was down for about 7.5 minutes** (20:39:59–20:44:38 and 20:45:10–20:47:40, as ATLAS's calls saw it; ATLAS
   kept its last inventory and logged "GAIA fleet unavailable" twice). GAIA takes about 2.5 minutes to start, and the
   rollout tool waited 90 seconds: the first roll failed on that wait, the restore failed on it again
   (`logs/attested-gaia-roll-first-attempt.json`), and the old container came up by itself two minutes later. The
   tool now reads `ROLLOUT_HEALTH_TIMEOUT` (default 90); the second roll ran with 480. Five of the minutes were this
   mistake; a roll of GAIA costs about 2.5 minutes in any case.
2. **The Attested hub was rolled on a smoke that had not passed.** In that image the import of the invoke module
   opens a database and failed in the throwaway container; the command went on to the roll regardless. The flag
   checks had passed before the import line, the previous image fails them, and the running container answers
   `stub enabled: False` with the flag set. The hub was healthy throughout.
3. Three smoke scripts needed a second try for reasons of the images, not of the change: ATLAS's image declares its
   settings empty, Metis validates search host names by DNS, and `python3 /tmp/smoke.py` in a hub image imports the
   copy in site-packages that the hub process never loads (run it from `/app`, as `kit/hub/smoke.py` says).

## Found on the way, not changed

- **Production mode is off on two of these services.** Metis on skopos-vps: `production: false` in its config and a
  false `METIS_PRODUCTION`; no mock provider and no `allow_test_provider` in the config, so the mock is refused there
  anyway. The factory: no `AIFACTORY_PROD`, and `AIFACTORY_DEMO_READONLY=1` — it runs as a read-only demo. With
  production mode on, its guard would report five blocking issues (the demo flag, no AIMarket contract address,
  simulated ZK, sandbox on the host daemon, SQLite pipeline). The new checks act only in production mode.
- The stub-invoke flag is off on all six hubs; the canary hub on competing-lab has no `AIFACTORY_PROD` at all.
- The factory log at start lists 14 products "stranded: state DEV_FIXING with no active task for 26855 min".
- Disk of attested: 93 % used, 12 G free. This rollout added two small image layers there.
