# Hub 3.26.3 on all six hubs: own ARD resources renamed, the pinned MCP name kept once · 21 December 2026 UTC

Owner, 21 December, after Jeff's reply on dawn@ietf.org to our ARD 1.0 letter («The identifier change seems necessary
for old identifiers too otherwise the old name would change to a "kind"»): «делай», «выкатывай», then «а мы можем
сделать чтобы и новая версия была и старая у балажа не падала?» and «так если балажу не сломаем почему сразу не
выкатить?». The reply to Jeff and Balázs is to be written after the roll («потом ответим»).

## The change (main 21a594a17, hub 3.26.3)

- The hub's own five resources are named as ARD 1.0 Appendix C advises a publisher that used colon-separated
  namespaces: `urn:air:<host>:mcp/gateway`, `…:agent/a2a`, `…:catalog/capabilities`, `…:registry/catalogue`,
  `…:index/agent-marketplace`. Under 1.0 the names they had since 3.18.0 (`…:mcp:gateway` and so on) read as
  name `mcp`, kind `gateway`. On 21 December at 06:12 UTC (hub 3.24.0, second overlay) we had restored those names
  because the AID interop tester pins one of them; Jeff's reply showed that keeping them keeps the wrong reading.
- The MCP server card is also listed once under its former name `urn:air:<host>:mcp:gateway`: same type, url and
  digest, `metadata.replacedBy` naming the current entry, tag `former-identifier`, no `representativeQueries`, no
  `displayName`/`description` (the card states them), signed like every own entry. The AID interop tester
  (agentcommunity/agent-identity-discovery, `packages/web/src/lib/interop/modelmarket.ts`, `checkLiveCard`) wants
  exactly one entry with `urn:air:modelmarket.dev:mcp:gateway`, of type `application/mcp-server-card+json`, url
  `https://modelmarket.dev/mcp/server-card` and a SHA-256 digest of the served card. The other four former names are
  pinned by nobody we know of (main has no reader of them outside tests, samples and docs), so they are not kept.
- **Remove the former-name entry once the tester has moved** to `…:mcp/gateway` (or accepts both): one function
  `ai_catalog.former_server_card_entry` and its call in `root_entries`, plus the tests that name it.
- Tests: full hub suite 4,604 passed, 70 skipped. Docs in five languages, release notes, `samples/well-known.json`.

## Another session's 3.26.2 first

The session "Appsflyer в Clickhouse" rolled hub 3.26.2 (main e656c1426, SQLite read fix; its kit
`/root/hub-3262-20261221`, its `r7`) to all six hubs (done by 16:31 UTC) while this change was in tests. I touched no
hub until it was idle (16:36 UTC; it confirmed no other hub roll today) and built 3.26.3 on its images. So this kit
is `r8` (three files, `expect-r8.txt` pre-hashes = main's 3.26.2 files, which every hub ran: checked by `build_r8.sh`
and `indep_r8.sh` before the build). Its rollback points and database copies were left as they are.

## How each hub got it

`build_r8.sh`: check the running files, build one `COPY tree/ /` layer on the running image, check the new files, run
`smoke_r8.py` offline in the new image (passes) and in the old one (fails on the version). `roll_hub.sh` backs up the
database to `/root/hub-backups/*-pre-3263-*` and swaps with `rollout_container.py`.

| Hub | UTC | Image / venv | Rollback |
|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`) | 16:36:48 | `modelmarket-hub:3.26.3-20261221` | `modelmarket-hub-security-prev-1797871008996128368` (3.26.2) |
| hunt (`signal-hunt-hub-1`, PG) | 16:37:51 | `hub-3263-20261221:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797871072465939762` |
| uni (factory-vps `modelmarket-hub-uni`) | 16:38:26 | `hub-3263-20261221:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797871108097569892` |
| hub.attestedmemory.net (`attested-memory-hub-hub-1`, PG) | 16:39:10 | `hub-3263-20261221:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797871151865417518` |
| independentai.network/hub (venv) | 16:39:33 | venv `hub-3263-20261221`, drop-in `zzzzzzzzzzzzzzzzzzzzzzz-hub-3263-20261221.conf` (23 z, after 3.26.2's 22) | `bash indep_r8.sh rollback` (back to `hub-3262-20261221`) |
| modelmarket.dev (factory-vps `modelmarket-hub`) | 16:40:32, right after a payout run, borrower themis only | `modelmarket-hub:3.26.3-20261221` | `modelmarket-hub-security-prev-1797871233702473353`; `roll_apex.sh <old tag>` waits for a payout run |

No migration. Database copies: `modelmarket-hub-pre-3263-20261221T163648Z.db`, `signal-hunt-hub-1-pre-3263-…T163751Z.dump`
(competing-lab), `modelmarket-hub-uni-pre-3263-…T163826Z.db`, `modelmarket-hub-pre-3263-…T164032Z.db` (factory-vps),
`attested-memory-hub-hub-1-pre-3263-…T163910Z.dump` (attested). Files the roll touches (`__init__.py`, `ard.py`,
`ai_catalog.py`) now equal main on all six; `mcp_gateway.py` stays as before on the five non-apex hubs (see the
3.26.0 note in `artifacts/hub-3240-ard10-2026-12-21/README.md`).

## Checks after the roll

- Health 3.26.3 on all six; restarts 0; no tracebacks; no PoolTimeout on attested; THEMIS healthy; the payout run
  after the apex swap succeeded (16:41:33 UTC).
- `verify_live.py` (an ARD 1.0 client, from outside): six hubs OK, 42 checks each (uni 33).
- `aid_card_check.py` (the tester's card check replayed): AID-CARD-OK, server-card entries `…:mcp/gateway` and
  `…:mcp:gateway`.
- The live AID tester itself, `POST https://aid.agentcommunity.org/api/interop/modelmarket` at 16:42:46 UTC: 6 of 6
  (unbound, bound, wrong-domain, card-digest, stale-endpoint, stale-digest).

## Not done

- Reply on dawn@ietf.org to Jeff (agreed, renamed) and Balázs (move the tester to `…:mcp/gateway` or accept both):
  owner: after the roll. Then remove the former-name entry once the tester has moved.
- PyPI 3.26.x and the mirror: the owner's step, as for 3.26.1/3.26.2.

## 3.26.4 (kit r9): a read filtering on 'grant' returns its pooled connection

Main `01fef9c2a` (worktree) / `03576430d` (Gitea). Two files over 3.26.3: `__init__.py`, `db_backend.py`
(`expect-r9.txt`: running 3.26.3 hashes, then new). `build_r9.sh` checks the running hashes, builds one `COPY` layer,
and `smoke_r9.py` must pass on the new image (3.26.4, `SELECT … WHERE kind = 'grant'` read-only) and fail on the old.

| Hub | Rolled (UTC) | Image | Rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`, SQLite) | 20:43:33 | `modelmarket-hub:3.26.4-20261221` | `modelmarket-hub-security-prev-1797885814322331434` | `modelmarket-hub-pre-3264-20261221T204333Z.db` 2.3M |
| hunt (competing-lab `signal-hunt-hub-1`, PG) | 20:43:55 | `hub-3264-20261221:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797885836778256433` | `signal-hunt-hub-1-pre-3264-20261221T204355Z.dump` 416K |
| uni (factory-vps `modelmarket-hub-uni`) | 22 Dec 03:51:39 | `hub-3264-20261221:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797911502346965101` | `modelmarket-hub-uni-pre-3264-20261222T035139Z.db` 130M |
| hub.attestedmemory.net (attested `attested-memory-hub-hub-1`, PG) | 22 Dec 06:07:28 | `hub-3264-20261221:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797919650006969560` | `attested-memory-hub-hub-1-pre-3264-20261222T060728Z.dump` 488K |
| independentai.network/hub (venv) | 22 Dec 06:08:07 | venv `hub-3264-20261221`, drop-in `zzzzzzzzzzzzzzzzzzzzzzzz-hub-3264-20261221.conf` (24 z) | `bash indep_r9.sh rollback` (back to `hub-3263-20261221`) | none (no migration; the venv script takes no copy) |
| modelmarket.dev (factory-vps `modelmarket-hub`) | 22 Dec 06:09:43, right after a payout run, borrower themis only | `modelmarket-hub:3.26.4-20261221` | `modelmarket-hub-security-prev-1797919784956321090` (themis: `themis-security-prev-1797919784956321090`) | `modelmarket-hub-pre-3264-20261222T060943Z.db` 8.2M |

Owner, 22 December: «Выкатывай хабы». Before the roll, main had no hub change since `03576430d` in the two files the
roll touches (`__init__.py`, `db_backend.py` in main = the kit's `r9` files, 3.26.4).

All six hubs on 3.26.4 by 06:10 UTC on 22 December:

- Health 3.26.4 on all six; restarts 0 (attested, apex, themis; Independent `NRestarts=0`).
- Payout run after the apex swap: 06:10:49 UTC, `Result=success`.
- The `granted_mc was never released` lines on Independent came from the old process (pid 1304295, last at 06:07:22
  UTC); the new process (pid 1348822) logged none, and attested logged no PoolTimeout or `never released` either.
  Apex logged two crawl 404s of other nodes (mirage.fyi, an x402 gateway), nothing else.
- `verify_live.py` (run from `aimarket-hub/` with its venv, an ARD 1.0 client from outside): six hubs OK, 42 checks
  each (uni 33). `aid_card_check.py`: AID-CARD-OK, entries `…:mcp/gateway` and `…:mcp:gateway`.

Left out of this roll: `aimarket-hub/terminal-home.html` and `aimarket_hub/static/start.html` from main `b6ac48320`
(English by default instead of the browser's language). The hubs serve different home pages: apex runs main's version
of `9af882a74`, attested, hunt and uni a version (`b814ba27…`) that is in none of main's last 60 commits of the file,
canary another (`41263085…`). Copying main's file would change more than the language on those hubs. The pages need a
roll of their own after a look at what each hub's home page should be.
