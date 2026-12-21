# Hub 3.24.0 on all six hubs: the ARD door speaks ARD 1.0 · 21 December 2026 UTC

Owner, 21 December, after Junjie Bu's reply on dawn@ietf.org (ARD 1.0 released 17 December, our eight points
answered): «Да, сравни», then «Если перевести хаб на 1.0, - переведи».

## The change (main f0a120e1a + d0e602dfd, hub 3.24.0)

- `/.well-known/ard.json` is the hub's AI Catalog document, the same bytes as `/.well-known/ai-catalog.json`,
  `application/ai-catalog+json` (ARD 1.0 §5.1).
- Trust is `trustManifests` (contributor = the hub's did:web; the manifest the AI Catalog door already signed, now with
  a `trustSchema` naming the did-web-eddsa-v1 profile).
- Catalogue capabilities are `urn:air:<host>:<product_id>/<capability_id>` (Appendix C). The hub's own five resources
  keep their 3.18.0 names (`…:mcp:gateway`, `…:agent:a2a`, `…:registry:catalogue`, `…:catalog:capabilities`,
  `…:index:agent-marketplace`); see "The second overlay".
- v2 terms under `extensions["dev.modelmarket.aimarket"]` (1.0's `metadata` takes scalars only).
- Search results are whole entries plus `score`/`source`, `pageToken`; filter keys include JSONPath path keys in the
  ARD Filter Path Profile; `GET /agents` answers `{items, total, pageToken}` with the Appendix A filter and `orderBy`;
  errors are `{errorCode, message}` as `application/json`; the root page links `rel="ard"` and `rel="ai-catalog"`.
- Tests: full hub suite 4,576 passed, 70 skipped (before the rebase onto 3.23.3); `tests/test_ard_conformance.py`
  validates every response against ARD 1.0's JSON Schema and CDDL.

## Another session's 3.23.3 at the same time

Main also held hub 3.23.3 (5f184673c, PostgreSQL connection reclaim, after hub.attestedmemory.net's seven-hour
PoolTimeout on 20 December), running nowhere at 05:4x UTC. The "impact +" session rolled it to all six hubs
(`hub-poolleak-20261221`) at 05:46–05:52 UTC while this kit was being prepared; my first build on the canary
stopped on its `expect` check (the running `__init__.py` had changed). I left `db_backend.py` to that session,
waited until it was idle, and built 3.24.0 on top of its images. So every hub now runs main's `db_backend.py` too.

## How each hub got it

Every file replaced equalled main before the change on all six hubs (`expect.txt`, `expect-r2.txt`, checked by
`build.sh`/`build_apex.sh`/`build_r2.sh` and `indep_*.sh` before and after the build). `smoke.py` runs offline in each
new image or venv (must pass) and in the old one (must fail).

| Hub | First overlay (f0a120e1a), UTC | Second overlay (d0e602dfd), UTC | Rollback containers / venvs |
|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`) | 06:00:52 `modelmarket-hub:3.24.0-ard10-20261221` | 06:12 `modelmarket-hub:3.24.0-ard10b-20261221` | `modelmarket-hub-security-prev-1797832852853887745` (3.23.3), `…-1797833572403116078` (first overlay) |
| hunt.modelmarket.dev (`signal-hunt-hub-1`, PG) | 06:01:44 `hub-ard10-20261221:signal-hunt-hub-1` | 06:12 `hub-ard10b-…` | `signal-hunt-hub-1-security-prev-1797832905176379745`, `…-1797833580998670946` |
| uni.modelmarket.dev (factory-vps `modelmarket-hub-uni`) | 06:02:05 `hub-ard10-20261221:modelmarket-hub-uni` | 06:13 `hub-ard10b-…` | `modelmarket-hub-uni-security-prev-1797832928123754019`, `…-1797833609011053716` |
| hub.attestedmemory.net (`attested-memory-hub-hub-1`, PG) | 06:02:18 `hub-ard10-20261221:attested-memory-hub-hub-1` | 06:13 `hub-ard10b-…` | `attested-memory-hub-hub-1-security-prev-1797832939137511706`, `…-1797833620768234267` |
| independentai.network/hub (venv) | 06:03:15 venv `hub-ard10-20261221`, drop-in `zzzzzzzzzzzzzz-hub-ard10-20261221.conf` | 06:15:20 venv `hub-ard10b-20261221`, drop-in `zzzzzzzzzzzzzzz-hub-ard10b-20261221.conf` | `bash indep_r2.sh rollback`, then `bash indep_ard10.sh rollback` (back to `hub-poolleak-20261221`) |
| modelmarket.dev (factory-vps `modelmarket-hub`) | 06:05:55, right after a payout run, borrower themis only | 06:14:46, after a payout run | `modelmarket-hub-security-prev-1797833156993148773`, `…-1797833687309983913`; `roll_apex.sh <old tag>` waits for a payout run |

Database copies before each container swap: `/root/hub-backups/*-pre-ard10-20261221T06*` (the change has no
migration). One extra copy on competing-lab (`modelmarket-hub-pre-ard10-20261221T060027Z.db`) is from a first attempt
that stopped before the swap (missing `service_env.py` in the kit).

**The apex image is 425 layers deep.** A `RUN` step on it fails (`mount options is too long`), so the apex (and the
second overlay everywhere) is built with one `COPY tree/ /` layer and no `RUN` (`apex/`, `r2/`); `build_*.sh` checks
every file in the new image and runs the smoke there. Flattening the apex image is worth doing before the next roll.
Files copied this way are `root:root 644` where the old ones were `hub:root 644`; the hub only reads them.

## The second overlay

After the first overlay the public AID interop tester (aid.agentcommunity.org/interop/modelmarket, Balázs Nemethi)
failed its ARD check: `packages/web/src/lib/interop/modelmarket.ts` pins `urn:air:modelmarket.dev:mcp:gateway`, and
f0a120e1a had renamed it `…:mcp/gateway`. ARD 1.0 reads the old string as name `mcp` and kind `gateway`, a valid
identifier, and asks that identifiers stay the same, so d0e602dfd restores the five own-resource names. After the
second overlay the tester passes all six checks (three live AID proofs, the ARD card digest, two stale fixtures).

## Checks after the roll

- `verify_live.py` from outside, as an ARD 1.0 client: all six hubs OK (21–26 checks each: both well-known names equal,
  `ArdManifest` and `ArdEntry` valid, pinned digests, every publisher manifest verified under the served did:web
  document, search, list, error shape). It failed on the canary before the roll (four checks), as it must.
- Health 3.24.0 on all six; 0 restarts, no tracebacks, no PoolTimeout on attested; THEMIS healthy; payout runs
  succeed after both apex swaps (06:07, 06:15:52 UTC).
- `docs/ard.md`'s Python example and `docs/ai-catalog.md`'s example verify live on modelmarket.dev.

## Third overlay (main 4741901bb), 06:49–06:53 UTC

After a check against every ARD 1.0 requirement (owner: «проверь у нас все сделано по ард 1 0», «Да, исправь»):
copied rows named under this hub (projected identifiers, publisher object) instead of `urn:air:<their host>:…`;
search `source` = the registry base URL; ARD `Error` bodies for 404/405/500 under `/ard/v1`. `r3/`, `expect-r3.txt`,
`build_r3.sh`, `indep_r3.sh` (venv `hub-ard10c-20261221`, drop-in with 16 z). verify_live: 28–37 checks OK on six.

## Hub 3.25.0 (main 22eb3d6b1), 07:23–07:29 UTC

Publishers' sample requests (`representative_queries` → ARD `representativeQueries`, migration 081, applied on start:
SQLite and PostgreSQL hubs checked), and the findings of an independent review agent (read-only, spec + live hubs):
AI Catalog `specVersion` "0.9" (the pinned text is the v0.9 release candidate), url-bound trust manifests for the hub's
own undigested entries, `pageSize: 0`. `tutu_esim.py` is main's, which carries e7843038a (Tutu quotes from
`plan_page_url`, 16 Dec) to uni, hunt, attested and Independent, where 1d85c38b4's file still ran (`expect-r4-b.txt`;
apex and canary already had it, `expect-r4-a.txt`). The rest of e7843038a (home page, i18n) is left out: those hubs keep
their own pages.

**Apex flattened.** No build on the 428-layer apex image mounted any more. `build_apex_flat.sh` exports the running
image's filesystem into one layer, restores its whole Config from a root-only generated Dockerfile (deleted after; values
never printed), checks that Config (Env, User, WorkingDir, Entrypoint, Cmd, ExposedPorts, Healthcheck, Labels) and every
file under `/app` and `/usr/local` (path, owner, mode, SHA-256) equal the old image's, then builds 3.25.0 on it: 3 layers.

| Hub | 3.25.0 image / venv | Rollback (3.24.0 third overlay) |
|---|---|---|
| hub.modelmarket.dev | `modelmarket-hub:3.25.0-20261221` | `modelmarket-hub-security-prev-1797838065393403947` |
| hunt | `hub-3250-20261221:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797838094372254282` |
| uni | `hub-3250-20261221:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797838105903540744` |
| attested | `hub-3250-20261221:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797838117824836871` |
| Independent | venv `hub-3250-20261221`, drop-in with 17 z | `bash indep_r4.sh rollback` |
| modelmarket.dev | `modelmarket-hub:3.25.0-20261221` (flat), after the 07:29:18 payout run | `modelmarket-hub-security-prev-1797838159944759518` (`roll_apex.sh <old tag>`) |

Rolling back to 3.24.0 leaves the `representative_queries` column in place; older code ignores it. After 3.25.0:
verify_live 31–40 checks OK on six, AID tester 6/6, docs example verified live, no tracebacks or restarts, payout
runs succeed, no PoolTimeout on attested.

## Hub 3.26.0 (main f09ecf0ed), 08:06–08:09 UTC

Publishers' ARD entries kept across hubs (`ard_entry`, migration 082), ranking by sample requests, seller hints,
`AIMARKET_DID_WEB_AT_ORIGIN`, `pageSize` over 100 refused. Overlay `r5/` (11 files, `expect-r5.txt`, all equal to main
22eb3d6b1 on all six hubs before the build), `indep_r5.sh` (venv `hub-3260-20261221`, drop-in with 18 z and
`AIMARKET_DID_WEB_AT_ORIGIN=1`). Independent's nginx now proxies the origin's `/.well-known/did.json` to the hub
(copy of the previous site file: `/root/hub-3240-ard10-20261221/nginx-independentai.network.before-did` on indep;
`nginx -t` passed, reloaded). Independent's five well-known entries and its catalogue snapshot are signed.

Left out: **`mcp_gateway.py` and `static/well-known/mcp/server-card.json`** of 2f5b56bef (another session's MCP tool
annotations, rolled to the apex only at 07:33 UTC as `mcp-annotations-2f5b56bef`). The apex keeps them (3.26.0 is built
on that image). The other five hubs run an `mcp_gateway.py` older than main even before 2f5b56bef, so main's file is not
a drop-in there; bringing them up to main is its own diff review.

| Hub | 3.26.0 image / venv | Rollback (3.25.0) |
|---|---|---|
| hub.modelmarket.dev | `modelmarket-hub:3.26.0-20261221` | `modelmarket-hub-security-prev-1797840458953304648` |
| hunt | `hub-3260-20261221:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797840472288502391` |
| uni | `hub-3260-20261221:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797840484944383642` |
| attested | `hub-3260-20261221:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797840496909294130` |
| Independent | venv `hub-3260-20261221` | `bash indep_r5.sh rollback`; nginx: copy the `.before-did` file back, `nginx -t`, reload |
| modelmarket.dev | `modelmarket-hub:3.26.0-20261221` (on `mcp-annotations-2f5b56bef`), after the 08:09:38 payout run | `modelmarket-hub-security-prev-1797840579151316250` |

After: verify_live 31–40 checks OK on six (Independent 39, signatures now verified), AID tester 6/6, the exact query
"Japan eSIM price for a one-week trip" scores the two quotes 93 (31 before), no tracebacks or restarts, payout runs
succeed, migration 082 applied.

## Sellers' sample requests (main 59ae64a45)

| Seller | Host, container | Change | Rollback |
|---|---|---|---|
| ATLAS 0.5.4 (17/17) | factory-vps `atlas-atlas-1` | image `atlas-054-queries-20261221:pack` (3 files over `atlas-handoff-wheel-20261220:8c89155b351c`), compose override image line | `/root/atlas054-20261221/compose-atlas-release.yml.before` over `/root/atlas052-20261213/compose-atlas-release.yml`, `up -d --no-deps atlas` |
| GAIA 0.6.1 + oracle_core 0.6.5 (73/73 live) | attested `gaia-gaia-backend-1` | image `gaia-061-queries-20261221:pack` (5 files over `gaia-open-eu-20261219:pack2`), `docker-compose.om-selfhost.yml` image line; GAIA takes ~3 min to answer after a start | `/root/gaia061-20261221/compose-om-selfhost.yml.before` back, same `up -d --no-deps gaia-backend` |
| Oracle family (42/42) | admin-vps `oracles-oracle-family-1` | image `family-queries-20261221:family`: family `main.py` and the JSON from main, and a **port** of the change into its running `oracle_core` 0.6.1 `protocol.py` (22 lines) | container `oracles-oracle-family-1-security-prev-1797841423573279965` |
| HESTIA (6 own + 35 agents + base-gas; 41/47 live) | competing-lab `hestia-hestia-1` | image `hestia-queries-20261221:hestia`: `/app/hestia` app.py, models.py, listing.py, app_routes/discovery.py and app_routes/invoke.py from main 53e1351fe (invoke.py and listing.py also carry main's 11-30 CodeQL hardening, which was not running); then every operator agent redeployed (`hestia_agents.cli deploy`, one `--only` per slug) and base-gas from its deploy.json. Handlers unchanged except package-check, which moved from 7d2fd0f35 to main's a86b0dace (CodeQL host check) | container `hestia-hestia-1-security-prev-1797843227777131086`; agents: redeploy from the previous commit |
| HESTIA `/agents/` catalogue + warden-scan (main bb638df94) | competing-lab `hestia-hestia-1` | warden-scan redeployed on WARDEN 0.43.5 (was 0.42.0); image `hestia-catalogue-20261221:hestia` = the line above plus `/app/docs/agents` rebuilt (34 agents, dynamis-check and market-translate added); all 34 catalogue digests equal the roster | container `hestia-hestia-1-security-prev-1797844037526809907` (the queries overlay); warden-scan: redeploy from 5c45d7408 |
| hestia-agents lint fixes (main 47cad739d) | competing-lab | market-translate, package-check, x402-check redeployed (layout only, tests and lint pass, live calls answer); image `hestia-catalogue2-20261221:hestia` with the rebuilt `/app/docs/agents`, 34 digests equal the roster | container `hestia-hestia-1-security-prev-1797845040580140716` |

The family runs `oracle_core` 0.6.1 and an older sortes: 7 files differ from main (security work of 2026-10-25 to
11-30 in `oracle_core` app/price_gate/_signing_key_storage and sortes vrf/capabilities, plus sortes'
`_signing_key_storage.py`). They are left out of this roll on purpose: the sortes signing-key storage change can change
how its VRF key loads, which would change the VRF public key verifiers pin; bringing the family up to main needs its own
review. Its compose file names an older image than the one running (`aicom-security:…-hc-live-20261031`); the container
was rolled with rollout_container.py, as before. Health is `/.well-known/ai-market.json` (`/health` answers 404).

### GAIA came up without its settings file, 08:18–10:33 UTC

The GAIA line above was rolled with `up -d --no-deps gaia-backend` but without `--env-file .env.gaia`. The compose
files read every setting as `${NAME:-default}`, so 14 of the 61 settings in `/root/aicom/gaia/.env.gaia` fell back to
empty or 0: `ORACLE_PRICE_GATE`, `ORACLE_TRUSTED_HUBS`, `ORACLE_PAID_TIER_SECRET`, `ORACLE_OPS_TOKEN`,
`GAIA_VERIFY_TOKEN`, `GAIA_FEEDER_ENABLED`/`_TOKEN`, `GAIA_ACTUATION_ENABLED`/`_TOKEN`, and the BarentsWatch, ICOS and
OpenAQ credentials. Effects:

- GAIA logged "price gate is off, so 71 priced capabilities answer any caller that reaches this port, unpaid", and
  iot.modelmarket.dev proxies `/ai-market/` publicly: priced reads called directly, past the hub, were free.
- It announced 73 capabilities, not 82. The "73/73 live" above was 73 of 73 announced. Missing: `gaia.adsb.read`,
  `gaia.ais.read`, `gaia.iot.read` (feeders off; `/feeder/v1/ingest` refused), `gaia.actuator.list`, `gaia.actuate`,
  `gaia.owner.command`, `gaia.owner.consumption`, `gaia.consumption.read` (actuation off), `gaia.ghg.read` (ICOS).
  modelmarket.dev's capability count fell from 351 to 343 at its crawl after 07:33 UTC; the owner noticed it there.

Fixed at 10:33 UTC (owner: «Да, пересоздай»): the same image `gaia-061-queries-20261221:pack`, recreated with the
documented command `docker compose -f docker-compose.yml -f docker-compose.om-node.yml -f docker-compose.om-selfhost.yml
--env-file .env.gaia up -d --no-deps gaia-backend`. Checks: all 61 settings in the container equal `.env.gaia`
(compared by name, values not printed); no price-gate warning at start; 82 capabilities announced; an unpaid call to
`gaia.power.price.read@v1` at iot.modelmarket.dev answers 402 with the hub as the way to pay, a free call answers 200;
modelmarket.dev shows 351 (343 federated) at 10:36 UTC.

**Any GAIA recreate on attested needs `--env-file .env.gaia`.** A rollback by the line above must use the same command.

## Not done

- PyPI 3.24.0 (and 3.23.3): the owner's step. `server.json` stays on its registry track.
- The AID stale fixtures under `/interop/aid/` are files of the old drafts' format; the tester reads them and passes,
  so they are left as they are.
- `representativeQueries`: the hub's own quotes, ATLAS, GAIA, the oracle family and HESTIA (its own and the
  operator's agents) carry them; the services that publish to attested and Independent are next. Six HESTIA
  tenants belong to other owners: their publishers add their own.
- Copied rows keep the publisher's `urn:air` entry since 3.26.0 when the peer is a hub that carries `ard_entry`; the
  first crawls after the roll fill it in.

## ARD state, 2026-12-21 ~10:45 UTC

`verify_live.py` now checks a copied entry the way an ARD client must: a row in another publisher's `urn:air`
namespace passes only with that publisher's own trust manifest, verified against the publisher's `did:web`
(before 3.26.0 no copied row could carry one, so the script refused them outright). All six hubs OK (31–40 checks).

| Hub | entries | own urn:air | publisher's urn:air kept | projected id | with sample requests |
|---|---|---|---|---|---|
| modelmarket.dev | 342 | 7 | 65 | 270 | 134 |
| hub.modelmarket.dev | 342 | 0 | 72 | 270 | 175 |
| hunt | 296 | 1 | 67 | 228 | 175 |
| uni | 92 | 1 | 0 | 91 | 0 |
| attested | 301 | 22 | 50 | 229 | 134 |
| Independent | 341 | 33 | 38 | 270 | 134 |

Projected ids are for sources that do not sign ARD entries themselves (sellers' v2 manifests); that is ARD's own
rule for indexed sources. Our services without sample requests on modelmarket.dev: Independent 35 + charon 3,
attested 23, SYMMARTYS relay 18, AI Factory 13, hunt 6, SKOPOS 4, HISTOR 3, MOMUS 3, LOGOS 1, the apex's own 5, and
UNI's six satellites (91 on uni). HESTIA's 41 reach modelmarket.dev at its next crawl (hub.modelmarket.dev already
has them). Third parties (agent-exec.448c.org 33, mach402 8, HESTIA tenants 6) write their own.

## Sample requests for our own services, and hub 3.26.1 (2026-12-21, 09:50–11:00 UTC)

Owner: «Примеры запросов у наших сервисов. - готовь». Every own entry on the six hubs now carries
`representative_queries`; on modelmarket.dev 304 of 351 entries do, the rest are other publishers' (agent-exec.448c.org,
mach402, six third-party HESTIA tenants). verify_live: six hubs OK (31–40 checks), no tracebacks.

| Service | Host · container | How | Rollback | Left out (lags main), why |
|---|---|---|---|---|
| UNI satellites (91) | factory-vps · `uni-satellite@*` units | 3 files into `/root/claudecode/aicom/uni` (equal to main before), 6 units restarted | `/root/uni-queries-20261221/` copies back, restart | — |
| AEGIS (23) | indep · `independentai-aegis` | backend copied to `/opt/independentai/releases/aegis-queries-20261221`, `products.py` + JSON, drop-in `zz-queries-20261221.conf` | remove the drop-in, daemon-reload, restart | `payments.py`, `main.py`, `topups.py` match no commit (edited on the host), `crypto.py` predates the 10-25 security work: a payment service, its own review |
| KOVA (8) | indep · `independentai-kova` | release copy `kova-queries-20261221`, drop-in with 9 z | remove the drop-in | — (running equals main) |
| claim.audit ×2, independentai.echo | independentai.network/hub | re-registered (operator), only the queries changed | — | — |
| CHARON (3) | indep · `charon-risk` | `caps.py` only | `/root/charon-queries-20261221/caps.py.before` | `billing.py` (matches no commit), `signing.py` (09-07, before the 10-25 security work) |
| attested ×6 + multica | attested | overlays `attested-queries-20261221:*`, `multica-queries-20261221:provider` | `*-security-prev-17978462…`, `multica-provider-security-prev-1797846416888091860` | — (running equals main) |
| SYMMARTYS 0.6.3 (18) | factory-vps · `symmartys` | overlay with symmartys files and main's whole `oracle_core` 0.6.5 (brings 11-28/11-30 changes, as GAIA has) | `symmartys-security-prev-1797846678934384736` | — |
| AI Factory (13) | factory-vps · `aicom-app-1` | `catalog.py` (three rolls, last `factory-queries-20261221:factory3`) | `aicom-app-1-security-prev-1797847009055826526` | — |
| Signal Hunt (5) | competing-lab · hunt hub | `register_capabilities.py` run once in the hub container | — | — |
| SKOPOS (4) | skopos-vps · `metis-skopos` | overlay `skopos-queries-20261221:skopos` | `metis-skopos-security-prev-1797847405991825786` | — |
| HISTOR (3) | histor-new · `histor-log-v2-log-1` | overlay `histor-histor:01419q-20261221` (app.py + main's 0.14.19 dataset files), `.env` HISTOR_IMAGE updated, MOMUS rebound to sha256:1c896c4e… | `histor-log-v2-log-1-security-prev-1797847693236335668`, `.env` copy in `/root/histor-queries-20261221/env.before`, then rebind.sh | — |
| MOMUS (7) | admin-vps · `momus-backend` | `capabilities.py` + the field ported into its `oracle_core` 0.6.4 | `momus-backend-security-prev-1797848272712949338` | MOMUS runs August–October code: 5 files older than main, `app.py` matching no commit, 2 files main no longer has. Bringing it to main is its own review |
| LOGOS (1) | admin-vps · `logos` | `aimarket.py` + ported `protocol.py` (same file as the family's) | `logos-security-prev-1797848376367246511`; nginx access log copy in `/root/logos-queries-20261221/` | its `oracle_core` predates 0.6.x security work (same as the family) |
| THEMIS (1) | factory-vps · `themis` (hub netns) | `capability.json`, `federation.py`, main's `agent.py` (11-30 CodeQL), ported `protocol.py` | `themis-security-prev-1797848700034620697` | its `oracle_core` as LOGOS |
| BASANOS (1) | admin-vps · `basanos-basanos-1` | `capability.json`, `federation.py`, ported `protocol.py` | `basanos-basanos-1-security-prev-1797848925480950655` | as LOGOS |
| eSIM, domains nodes | factory-vps · `*-federation` | ported node.py (aimarket-hub 3.15.26), one line in the bind-mounted node.toml | `*-security-prev-179785022…`; toml copies in `/root/node-queries-20261221/` | the nodes run aimarket-hub 3.15.26 |
| DYNAMIS node | competing-lab · `dynamis-node-1` | ported node.py (3.22.8) + node-paid.toml; compose image line updated (copy in `/root/dynamis-node-queries-20261221/`) | `dynamis-node-1-security-prev-1797850274573735328` | runs aimarket-hub 3.22.8 |
| apex-local math.factor, weather.witness, aicom.diagnose, gaia.actuate; uni.answer | modelmarket.dev, uni DB | `upsert_capability` with only `representative_queries` changed (checked) | — | — |

**Hub 3.26.1** (main `66c80e7a1`, kit `r6/`, `expect-r6.txt`, `build_r6.sh`, `indep_r6.sh`): aimarket node reads
`representative_queries` from node.toml; pipeline.run and dynamis.chat.pack listings carry them. Built over each hub's
running image, which for five hubs was another session's `toxic-flow-6b51c1728` roll (in main; it does not touch these
files). Rollbacks: canary `modelmarket-hub-security-prev-1797850602469464900`, hunt
`signal-hunt-hub-1-security-prev-1797850610262536297`, uni `modelmarket-hub-uni-security-prev-1797850676545785162`,
attested `attested-memory-hub-hub-1-security-prev-1797850704752166812`, Independent `bash indep_r6.sh rollback` (back to
their `hub-toxic-flow-6b51c1728` venv), apex `modelmarket-hub-security-prev-1797850824467558737` (rolled after the
11:00:23 payout run; THEMIS recreated inside the new namespace on its own image).
