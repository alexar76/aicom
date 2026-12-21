# Hub 3.26.2 on six hubs: a read leaves no statement open on the shared SQLite connection (2026-12-21)

Owner, 2026-12-21: «Выкати». The change is main `e656c1426` (cause, fix and test evidence:
`artifacts/hub-topup-race-2026-12-21/README.md`). Two files change in a running hub:
`aimarket_hub/db_backend.py` and `aimarket_hub/__init__.py` (the version). No migration, no setting changed.

## Before the roll (16:23–16:25 UTC)

- Open alerts: disks only (oracle, factory, factory-vps, competing-lab, metis, attested); none about a hub.
- All six hubs ran 3.26.1, and on every one the two files had the hashes the change was made from (`expect-r7.txt`,
  checked again by `build_r7.sh` / `indep_r7.sh` right before each build). So nothing in main was left out of the
  roll and nothing running was newer than main for these files.
- `docker diff` on the five containers: no file changed by hand inside them (only `__pycache__` folders).
- SQLite hubs, the ones the fix concerns: modelmarket.dev, hub.modelmarket.dev, uni.modelmarket.dev. hunt, attested
  and Independent keep their data in PostgreSQL and got the same two files so that all six run one version.

## How each hub got it

Kit `/root/hub-3262-20261221` on competing-lab, factory-vps, attested and indep (this folder; same bytes, checked).
`build_r7.sh` builds one `COPY` layer over the running image, checks both files in the new image and runs
`smoke_r7.py` offline in it (must pass) and in the old image (must fail). `roll_hub.sh` copies the database to
`/root/hub-backups/*-pre-3262-*` and swaps the container with `rollout_container.py`, which restores the previous
container if health does not answer.

| Hub | Switched, UTC | Now runs | Rollback |
|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`, SQLite), first | 16:26:36–16:26:45 | `modelmarket-hub:3.26.2-20261221` | `modelmarket-hub-security-prev-1797870397550466381` |
| hunt.modelmarket.dev (competing-lab `signal-hunt-hub-1`, PG) | 16:27:20–16:27:30 | `hub-3262-20261221:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797870441855090214` |
| uni.modelmarket.dev (factory-vps `modelmarket-hub-uni`, SQLite) | 16:28:28–16:28:39 | `hub-3262-20261221:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797870511665383848` |
| hub.attestedmemory.net (`attested-memory-hub-hub-1`, PG) | 16:29:10–16:29:23 | `hub-3262-20261221:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797870552088752438` |
| independentai.network/hub (venv, PG) | 16:29:42–16:29:46 | venv `hub-3262-20261221`, drop-in `zzzzzzzzzzzzzzzzzzzzzz-hub-3262-20261221.conf` (22 z) | `bash indep_r7.sh rollback` (back to venv `hub-3261-20261221`) |
| modelmarket.dev (factory-vps `modelmarket-hub`, SQLite), last | 16:30:31–16:30:43, right after a payout run, only THEMIS in its namespace | `modelmarket-hub:3.26.2-20261221` | `modelmarket-hub-security-prev-1797870632626995597`; to go back: `bash roll_apex.sh modelmarket-hub:3.26.1-20261221` (waits for a payout run) |

The canary was checked from outside before the others were touched (40 ARD client checks, 40 parallel searches all
200, no error in its log).

## Checks after the roll (16:31–16:34 UTC)

- `/.well-known/ai-market.json` says 3.26.2 on all six; catalogues: 351, 351, 309, 93, 310, 351 tools.
- `verify_live.py` (the outside ARD 1.0 client check of the 3.24.0 roll): 40 checks passed on five hubs, 31 on uni.
- Logs since each start: no `database is locked`, `Traceback`, `never released`, `OperationalError` or
  `InterfaceError` and no 5xx, on the five containers and in Independent's journal.
- Apex: 60 parallel searches all 200; THEMIS 200 on 9460 (recreated in the new namespace on its own image);
  the payout unit ran at 16:31:38 with `Result=success`; `histor declare --check` of main's `server.json` against
  `modelmarket.dev/mcp` passes (13 tools, digest unchanged).
- One thing seen once: at 16:31, one minute after its restart, Independent's `ard.json` and `ai-catalog.json`
  differed in a single pair of fetches; three pairs a minute later were identical and `verify_live.py` (which
  compares them) passed. Not followed further.

Not checked: a real concurrent top-up redemption on a live hub (it needs real payments); the fix is proven by the
tests and the Linux repeats in the other record.

## Left on the hosts

- Kit folders `/root/hub-3262-20261221` (four hosts), the new images, base tags `hub-base-3262-<container>:live`,
  database copies `/root/hub-backups/*-pre-3262-20261221T16*` (2.3 MB, 416 KB, 130 MB, 488 KB, 8.1 MB), the six
  rollback containers / the previous venv named above. Removal is the owner's call (rollback paths).

## Not done

- PyPI has 3.26.0; 3.26.2 is not built or uploaded.
- The GitHub mirror of `aimarket-hub` is behind (colleague task §234); the MCP Registry entry is 3.22.8 (§236).
