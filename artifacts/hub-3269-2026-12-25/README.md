# Hub 3.26.9 on six hubs · 25 December 2026 UTC

Owner: «Выкатить хаб 3.26.9». Everything in main since 3.26.7 (`9d492b363`..`41a8cde12`): the corrections of the
25 December audit, pull request aimarket-hub#26 (the delivery floor, off unless `AIMARKET_OBSERVED_DELIVERY_FLOOR` is set),
and the money fixes: a bare API key no longer spends a mandate-only balance, a payment the chain cannot confirm yet is not
answered with a new invoice, buyers through the fee splitter are served, a dead escrow verdict closes. No setting was added.

## How

`sync_tree.sh` takes the 40 package files that differ; `build.sh` lays them as one `COPY` layer on the image each container
ran, after checking that the running copies are the ones the change was made from; `smoke.py` must pass offline in the new
image and fail in the old one. `roll_hub.sh` / `roll_apex.sh` / `indep.sh` as in the 3.26.7 kit, `/root/hub-3269-20261225`.

- Migration 083 adds two empty tables. 3.26.7 was started on a database migrated by 3.26.9 and answered normally (SQLite).
- Before the build every package file of the six hubs was compared with 3.26.7's sources. modelmarket.dev was equal. The
  other five shared five older files. `mcp_gateway.py` and the MCP server card are main's everywhere now: the
  gateway holds the price ceiling of the direct tools, and those hubs gain the tools' titles and risk annotations.
- **Left out on those five:** `external_services.py`, `landing.py`, `static/llms.txt`. They carry modelmarket.dev's
  Ni Biashara listing and eSIM links; those listings show only on that host.

## Tests

Full suite on main: 4,924 passed. On the tree the five hubs run (three older files): 54 affected test files, 1,096 passed and one
expected failure, `test_apex_exposes_external_provider_references_without_catalogue_offers`, which reads the listing left out above.

## Rollout

| Hub | Switched | Rollback |
| --- | --- | --- |
| hub.modelmarket.dev | 20:46 | `modelmarket-hub-security-prev-1798231581539671853` |
| hunt.modelmarket.dev | 20:47 | `signal-hunt-hub-1-security-prev-1798231638020790296` |
| uni.modelmarket.dev | 20:47 | `modelmarket-hub-uni-security-prev-1798231640541217880` |
| hub.attestedmemory.net | 20:47 | `attested-memory-hub-hub-1-security-prev-1798231639343608246` |
| independentai.network/hub | 20:47 | `bash indep.sh rollback` (venv `hub-3267-20261223`) |
| modelmarket.dev | 20:48, after a payout run, only THEMIS in its namespace | `modelmarket-hub-security-prev-1798231715805021364` |

Database copies: `/root/hub-backups/*-pre-3269-20261225T204*`; Independent's roll makes none.

After: `snapshot.py` before and after differs only in the version and the MCP annotations; `verify_live.py` 33 to 42 checks and
`verify_pricing.py` 31 to 36 pass on the five public addresses (hunt was compared on its host); 40 of 40 files equal main
in the five containers; no restarts, no tracebacks; payout runs succeed. The one mandate-only account of modelmarket.dev is
refused on its bare key (`402 mandate_required`; read-only check, nothing was charged).
