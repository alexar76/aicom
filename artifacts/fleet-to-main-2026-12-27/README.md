# Services brought to `main` on 27 December 2026

The owner asked for everything in `main` to run in production («все на прод»). Every running container on the six hosts was compared with `main` at `07bed752c`, file by file. Services whose loaded files differed in behaviour were rebuilt from the image they were running plus only the files that differ, except `domains-node`, which was built from its own Dockerfile because its dependencies had changed too.

Each image was checked before the switch: every compared file has the hash it has in `main`. Each switch kept the container's settings, waited for its health address and kept the previous container for a rollback.

## What went live (UTC)

| Time | Service | Host | Image | What changed for users |
|---|---|---|---|---|
| 08:24 | HISTOR | histor-new | `histor-log-v2:main-07bed752c` | page titles that name the server, latest change in the first HTML, digest cross-check fixes (0.14.32) |
| 08:40 | HESTIA | competing-lab | `hestia-main-20261227:hestia` | audit fixes of 25 December; database migration 012 |
| 08:40 | escrow-signer | skopos-vps | `escrow-signer-main-20261227:signer` | audit fixes of 25 December |
| 08:46 | AI service mesh | factory-vps | `aicom-mesh-api-main-20261227:api` | visitors are told apart behind the proxy (`MESH_TRUSTED_PROXIES`) |
| 08:48 | lottery relayer (test network) | factory-vps | `ailottery-relayer-uni-main-20261227:relayer` | audit fixes |
| 08:50 | GAIA | attested | `gaia-main-20261227:pack` | audit fixes of 25 December |
| 08:51 | ATLAS | factory-vps | `atlas-main-20261227:pack` | audit fixes of 25 December |
| 08:53 | SYMMARTYS 0.6.4 | factory-vps | `symmartys-main-20261227:sym` | one host's stalled callbacks no longer delay everyone's timers |
| 08:56 | playground | attested | `playground-main-20261227:playground` | starter archives rebuilt from today's sources; archive names come from a fixed list |
| 09:00 | Emberline, Plinth, Seamark, Solrecord, Tideline, Smokeproof | skopos-vps | `<desk>-api-main-20261227:api` | payment fixes since October: separate amount ranges per desk, one payment per transfer, the scan resumes after downtime, rate limits per visitor. Checkout stays closed (demo mode) |
| 09:03 | domains-node | factory-vps | `domains-node-main-20261227:node` | an expired refund is prepared again instead of stopping. Still demo mode |
| 09:04 | both monitors | factory-vps | `alien-monitor-main-20261227:live`, `:monitor` | the Base addresses of the 14 December capital-exchange contracts (the old set was shown until now), WARDEN ruleset 26 |
| 09:07 | CHRONOS, oracle family | admin-vps | `oracle-chronos-main-20261227:chronos`, `oracle-family-main-20261227:family` | publicly exposed keys are refused, for the VRF oracle too |
| 09:07 | platon | admin-vps | `platon-backend-main-20261227:backend` | the same key list; error texts no longer echo internals |
| 09:12 | BASANOS | admin-vps | `basanos-main-20261227:basanos` | its store is written in one rename, so a crash cannot leave a torn file |
| 09:07–09:08 | METIS search ×2 | attested, factory-vps | `metis-search-main-20261227:search` | the mock model provider is refused in production |
| 09:08 | landing generator page | factory-vps | `aicom-landing-main-20261227:landing` | texts of the visitor journey |
| 09:09 | HELIOS 0.2.2, service and worker | attested | `helios-main-20261227:serve`, `:worker` | a video hidden by an operator is not published again by the worker |

## GAIA was down for four minutes

The first attempt used `scripts/security/rollout_container.py`. It waits 90 seconds for health; GAIA needs about 2 min 20 s to start. The tool gave up and restored the old container, which had to start from cold as well: **GAIA did not answer from 08:39:58 to 08:44:12**. The second attempt followed `gaia/docs/ROLLING-DEPLOY.md` (a warm standby on another port, then back): 280 of 280 outside requests answered, the slowest in 1.0 s. `gaia_switch.py` in this folder is the driver that was used. Do not use `rollout_container.py` for GAIA.

## Checked before the switches

GAIA 1,236 tests, ATLAS 873, HESTIA 901, escrow-signer 230, mesh 56, SYMMARTYS 215 (one more needs `dilithium-py`, missing in that environment, and fails on the old code as well), playground 199, desk kernel 117, Emberline 104, domain kit 77, monitor 1,183, oracle core 269, sortes 54, CHRONOS 22, BASANOS 111, platon 106, METIS search and providers 26, HELIOS 105. The lottery relayer: 131 passed, 6 could not run because the Solidity libraries are absent in this worktree. The four rebuilt starter archives were installed and run in gVisor with their own `smoke_starters.py`.

Test files that need PostgreSQL were skipped for HISTOR, HESTIA and ATLAS.

HELIOS: the check that the worker was idle did not work (`docker top` refused the format). Its queue was empty and its journal had no event since 26 December 10:53, so no render is known to have been interrupted.

## Later the same day: `warden.scan@v1` on WARDEN 0.45.0 (10:53 to 10:55 UTC)

The agent on HESTIA was WARDEN 0.43.5, ruleset 25. It is now 0.45.0, ruleset 26 (main `b7cf54f28`): agent redeployed at 10:53:18 UTC, hearth switched at 10:54:44 to `hestia-ws45-20261227:hestia`.

The image adds 17 files to `hestia-main-20261227:hestia`: the rebuilt `/agents/` catalogue (14), the landing page and both console scripts with English by default (in main since 21 December, not running until now), and `hestia/__init__.py` (it said 0.2.0). No other file of `/app/hestia`, `/app/console` or `/app/docs` differs from main, except 27 documents that the image does not carry.

- In the hearth's runner image all seven recorded answers equal Node's. The seventh, an instruction split by line breaks in an input schema, got `allow` from the old bundle and gets `block` now. A list of 120 tools takes 2.4 s (2.0 s before; the limit is 10 s).
- From outside: seven of seven answers equal, 42 of 42 tenants running, all 34 catalogue digests equal the roster, a paid agent still answers 402, documents in five languages name 0.45.0.
- The hearth answered 502 for three seconds during the switch.
- The first attempt named a health address that does not exist (`/healthz`); the script stopped before it touched the container. The address is `/health`.

Rollback: container `hestia-hestia-1-security-prev-1798368883991102757`; the agent: `cli deploy --only warden-scan` from `7e1b54786`. Kit: `/root/hestia-ws45-20261227`.

## Left as it is, and why

- **AI Factory backend (`aicom-app-1`) and `aicom-diagnostics`, `remediation-fixer`**: 110 to 149 files behind. Seven files of the running backend match no version in the history, so an overlay could undo a fix made on the server. It needs its own rebuild and test run.
- **MOMUS (`momus-backend`, `momus-verifier`, `momus-treasury`, `skopos-remediation`)**: the receipt that WARDEN 0.45.0 was published under is valid until 28 December 20:18 UTC and MOMUS was not touched while the release was going out. The backend's differences are error texts and one evaluation cache; the other three run role-specific mixes.
- **THEMIS, LOGOS, PRAXIS**: in the shared `oracle_core` only comments, log texts, a version string and support for expiring observations differ, and none of them uses the last one. THEMIS also shares the hub's network.
- **forecast-watch ×2**: seven GAIA files that it does not import.
- **`histor-log-v2-guard`, `histor-head-witness`**: independent watchers on older builds; they check the log and do not serve it.
- Unused copies (`build/`, a second `site-packages` copy) in the hubs, the eSIM store and the Attested services.

## Rollback

The previous containers are kept as `<name>-security-prev-<stamp>` (GAIA: `gaia-gaia-backend-1-security-prev-main-20261227`; HISTOR: `roll.sh rollback` in `/root/histor-main-20261227.ozuj0H`). Each kit folder on the host, `/root/<service>-main-20261227`, holds the file list before and after, the compose file before the pin was changed and the switch log. Databases were copied first for HESTIA (`/root/hestia-backups/`), the six desks and domains-node (in their kits).

Compose pins were updated wherever the running image was pinned. METIS search on factory-vps still has its old pin in `/opt/argus-web-public/releases/search-20261202/`, which is a release record.

`make_kit.py` compares a container with `main` and collects the files that differ; `build.sh` builds the image from them and checks the result.
