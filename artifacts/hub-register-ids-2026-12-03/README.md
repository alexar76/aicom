# Rollout 2026-12-03: new capabilities for outside callers (owner: «Да, выкатывай»)

Code: aicom main `4df1ea992`..`bb8d27ff3` plus the summary fix committed with this record. Order as planned, each
step checked before the next. Times are server UTC.

| step | host | live at | new | previous (rollback) |
|---|---|---|---|---|
| hub safety gate | factory-vps, `modelmarket-hub` | 17:48:35 | `modelmarket-hub:3.22.0-regids-20261203` (`b68e97e4…`), one file over the running `audit2-20261202` | container `modelmarket-hub-security-prev-1796320116032445035` (`075f109d…`); DB backup `/root/hub-backups/modelmarket-hub-pre-regids-20261203T174835Z.db` |
| SYMMARTYS 0.6.0 | factory-vps, `symmartys` | ~17:53 | `symmartys:0.6.0-cv-20261203` (`a561e227…`), seven files over the running `aicom-security:symmartys-hc-live-20261031` | `symmartys-security-prev-1796320384067164942` (`fcc6e798…`) |
| apex crawl | factory-vps | 17:53:55 | hub lists `symmartys.company.verify@v1` ($0.005) and `company_lookup` with `company_number` | — |
| package.check@v1 | competing-lab hearth | ~17:56 | tenant `package-check` (cli deploy `--only package-check`) | `DELETE /v1/tenants/package-check` with the deploy token |
| hearth catalogue | competing-lab, `hestia-hestia-1` | 17:58:16 | `aicom-security:hestia-hearth-pkgcheck-20261203` (`8445e8c9…`): only `/app/docs/agents` | `hestia-hestia-1-security-prev-…` (`519a61bc…`, catalogbt-20261122); ledger dump `/root/hestia-backups/hestia-pg-pre-catalogue-pkgcheck-20261203T175816Z.sql.gz` |
| HISTOR search | HISTOR host | 18:04:52 | `histor-histor:steady-search-20261203` (`b08463a1…`): store.py + app.py | `cd /root/histor-steady-search-20261203 && ./switch.sh rollback` → `18e89b8b`, then rebind MOMUS again |
| MOMUS rebind | admin-vps | ~18:07 | bound to `b08463a1…` (WARDEN byte-identical, rebind free) | — |
| gateway | factory-vps, `okx-a2mcp` | ~18:10 | `okx-a2mcp:prod-20261203-bb8d27ff3` (`deploy.sh`) | stopped `okx-a2mcp-prev` (`prod-20261130-84667735f`) |
| SYMMARTYS summary fix | factory-vps | ~18:14 | `symmartys:0.6.0-cv2-20261203` (`d6c75509…`), counterparty.py only | `symmartys:0.6.0-cv-20261203` |

Kits: `kit/` here (hub), `../symmartys-0.6.0-rollout-2026-12-03/` (kit, kit-summary), `../hestia-catalogue-package-check-2026-12-03/`,
`../histor-steady-search-2026-12-03/` (switch.sh, switch.log on the host).

## Checks

- Every overlay was built FROM the running image after its files were found to be main's before this work (hub
  `safety_gate.py` `427b91c4…`; SYMMARTYS five files; HISTOR store.py `c05a8653…`, app.py `07075b63…`; the hearth's
  catalogue = main's 96 files, and all 32 agents' running handler hashes equal the repository's).
- Hub: smoke in the image (register numbers and coordinates pass, an SSN is still refused, the plugin shim is the same
  gate); rolled right after a payout run with only `themis` in the namespace. Live: `lei_lookup` by name (refused as
  class:PII before) and a Tokyo point with six decimals answer.
- SYMMARTYS: its tests inside the new image (Python 3.11, clean environment): 201 then 202 passed; the one failure reads
  the source tree's pyproject.toml. Health ok, 17 capabilities, three sanctions lists, signing key `RxFtZIsx…` = the
  key the hub pins. Through the hub (trial): company.verify `FR27552032534` → DANONE confirmed (VIES FR busy at that
  moment and named unavailable); company.lookup NO `923609016` → EQUINOR ASA (refused as PII before), second call
  `cached: true`, evidence URL `…/enheter/{company_number}`.
- package.check: `cli verify` reports "NOT DETERMINISTIC" because `as_of` is the registry's Date (only field that
  differs between two calls). Live in the WebAssembly sandbox: reqeusts not_found (nearby: requests), react ok
  (history too large, read per version), boto3 caution (a day-old release), loadsh suspicious; 2.5–4.1 s.
- HISTOR: 68 tests in the image; switch.sh: every route 200, `sort=steady` answered `steady` (130 for postgres),
  default answered `changes`, ML-DSA key file intact; `/opt/histor/histor` synced.
- Gateway: `/tools/mcp/dev` lists package_check, find_server, check_server; all answered live; `_counters` shows
  `tools/alias:*` and the new tools. The deploy-check calls (UA `aicom-deploy-check-20261203`, about 15 between
  18:10 and 18:16) came from an address not in AICOM_OWN_IPS and are counted as outside calls.

## Not done

- Other five hubs keep the old gate (only the apex routes SYMMARTYS).
- The relay account that buys for the free doors had about $4.32 on 12-03; company_verify costs $0.005.
