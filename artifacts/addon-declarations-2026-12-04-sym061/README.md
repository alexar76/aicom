# SYMMARTYS 0.6.1: two of its own schema discrepancies fixed (owner, 2026-12-04: «исправь»)

Both were found during the recheck (`../addon-declarations-2026-12-04b/README.md`) and both were visible on prod.

1. `symmartys.calendar.check@v1` gave `country` a default of `DE` that no code applied. A call naming neither a
   country nor a market was refused ("give either country … or market"), and the hub passed that refusal on as a
   server error.
2. `symmartys.company.lookup@v1` described `company_number` as including "GB company number", while `country`
   offers GB only where a Companies House key is held. The apex has none: `enum` NO, FR, CZ, FI.

## Change (main `f56e44cd1`, Gitea the same)

- `symmartys/symmartys/capabilities.py`: the calendar schema gains `anyOf` country / market. `DE` becomes an example
  (`examples`; the hub's federation assay reads examples first), not a default. The country description now reads
  "e.g. DE; give country or market". The `company_number` description is built from `registries.available()`, the
  list that already gives `country`'s `enum`. Answers are unchanged.
- Version 0.6.0 → 0.6.1 (pyproject, `__init__`, CHANGELOG, the migration test), because 0.6.0 is on PyPI.
- Tests: two new ones. The calendar schema is checked against what `workdays.check` does (neither is refused,
  either answers). The `company_number` description is checked with and without the key. Local run: 208 passed;
  one failure needs `dilithium-py` and fails the same way on clean main. In the image: 204 passed; one failure reads
  the source tree's `pyproject.toml`, as on 2026-12-03.
- Door (`okx-a2mcp/src/mcp/symmartys-tools.json`): the two changes, with `source` and `read_at` updated. Every
  other tool's schema, description and price was compared with 0.6.1's `build_spec` and is equal. The comment on the door's business_days precheck now says that SYMMARTYS
  declares the need. Gateway tests: 119 passed.

## Rollout

- SYMMARTYS on factory-vps: `symmartys:0.6.1-20261204` (`f074f1e3…`), an overlay of `__init__.py` and
  `capabilities.py` over the running `symmartys:0.6.0-cv2-20261203` (kit `../symmartys-0.6.1-rollout-2026-12-04/kit`;
  `expect.txt` matched the running files first; no container borrows its network namespace). Rolled with
  `rollout_container.py` and a health check, started 06:55:36 UTC. Previous kept as
  `symmartys-security-prev-1796367334965772734`. Health: ok, version 0.6.1, 17 capabilities, sanctions lists EU,
  OFAC-SDN and UK. `signer_public_key` `RxFtZIsx…`, as before. Its manifest shows both changes.
- Gateway `okx-a2mcp:prod-20261204-f56e44cd1`, started 06:59:29 UTC. Previous kept stopped as `okx-a2mcp-prev`
  (`prod-20261204-8e33b74a8`).
- Registry: emporion and symmartys **1.0.5**, issued 2026-12-04T06:59:53Z. Contract
  `sha256-1QefinvqT7PI/OdRtXnFX/JcQDLBVZgnkl+rH/l9qow=` (equal to HISTOR's computation). Declaration hashes
  `sha256:d698a1cf…30de` (emporion) and `sha256:2ac4e964…357f` (symmartys). Valid by HISTOR's verifier; its listing
  check: verified; served bytes: equal; `mcp-publisher validate`: valid. Published from
  `/opt/mcp-registry/entries-20261204c/`; both read back as latest and active.
- Every changed door's live tool-set digest equals its latest statement: coding-agents 1.0.1, mcp-security 1.0.3,
  emporion 1.0.5, symmartys 1.0.5. weather and domains stay 1.0.1.
- Through the door: business_days shows `anyOf` and the example. `business_days {}` → `input_required` without a hub
  call. `company_number` names only NO, FR, CZ and FI.

Names: this round first sat in `artifacts/addon-declarations-2026-12-04c/` with the remote work folder
`/root/addon-declarations-20261204c` and `/opt/mcp-registry/entries-20261204c/` on the apex. Another session
(MCPpedia request: mcp-security 1.0.4 without its repository member) used the same three names minutes later, so
this record moved here. My signing finished at ~07:00 UTC and removed its `in/` and `sig/` before that session's
run; `entries-20261204c/` holds this round's emporion and symmartys 1.0.5 manifests.

## Still open

- ~~The apex hub's own catalogue still held the 0.6.0 schemas at 07:01 UTC~~: by 07:05 UTC its manifest shows both
  changes (it re-reads providers every hour, `AIMARKET_CRAWL_INTERVAL_S=3600`).
- PyPI has `aimarket-symmartys` 0.6.0; 0.6.1 is the owner's to publish. The GitHub mirror `symmartys` is the
  colleague's (colleague task §200).
- HISTOR `/declared` shows "differs" until its queue re-reads the doors (as in the second round).

## Rollback

- SYMMARTYS: on factory-vps, `cd /root/symmartys-061-20261204/kit && python3 rollout_container.py symmartys --image
  symmartys:0.6.0-cv2-20261203 --health http://127.0.0.1:9351/health` (this version of the script has no `--rollback`;
  the same roll with the previous image).
- Gateway: `docker rm -f okx-a2mcp && docker rename okx-a2mcp-prev okx-a2mcp && docker start okx-a2mcp` (back to
  `8e33b74a8`, whose copy matches emporion/symmartys 1.0.4; then publish a 1.0.6 carrying the 1.0.4 pointer).
- Registry: a later version without the pointer withdraws a declaration. Nothing is deleted from the registry.
