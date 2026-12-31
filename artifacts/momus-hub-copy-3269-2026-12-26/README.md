# The hub copy MOMUS checks: 3.22.6 to 3.26.9 · 26 December 2026 UTC

Owner: «Обнови хаб MOMUS». `ecosystem-aimarket-hub-1` on admin-vps is a small hub of its own (SQLite, 43 tools, 3 peers).
`MOMUS_TARGET_HUB_URL` of `momus-backend` and `momus-verifier` names it, and in the last day nobody else called it. It had stayed
on the 2 December image while the six public hubs moved on. Those six were not touched: they run 3.26.9 since 25 December.

## How

- The running package was compared with its source revision `f80d7ee4a`: 234 of 234 files equal. The dependencies in
  `pyproject.toml` did not change since then.
- `sync_tree.sh` takes the 82 package files that differ (5 are new) from `b236baa22`; `roll.sh build` lays them as one layer. This copy
  equals main in full, the three modelmarket.dev page files included.
- `roll.sh rehearse`, on a copy of the live data without network: 3.26.9 applied migrations 079 to 083 and answered; then 3.22.6
  answered on the migrated copy with the same row counts. The rollback needs no database restore.
- `roll.sh switch` at 05:02:50, a few seconds of downtime. No setting added or removed; same port, volume, network and address.

Before and after (`before.txt`, `after.txt`) differ in the version, the MCP tool annotations (0 to 9) and `/pricing` (404 to 200, a page
added in 3.26.7). No restarts, no tracebacks. MOMUS's scheduled scan at 05:09:33 read the new version and closed normally.

## Rollback

Stopped container `ecosystem-aimarket-hub-1-security-prev-1798261370388750785`: stop and rename the new one, rename this one back,
start it. Databases and keys as they were: `/root/hub-backups/ecosystem-aimarket-hub-1-pre-3269-20261226T050249Z`.

## Found and fixed: MOMUS's hub check did not test the payment gate

`unpaid_invoke_refused` had two faults, and either alone made it pass every real hub:

- It sent `{capability_id, input}`. The hub requires `product_id` and answers 422 before it looks at payment. Every hub request
  of the last 24 hours, 92 of 92, was such a 422, recorded as "Paid capability correctly withheld without payment (status 422)".
  MOMUS has logged 11,250 hub scans since 29 August; how many of the older ones were 422 was not counted.
- It recognised unpaid work only under `output`. aimarket-hub answers `result`, so a hub giving paid work away would have passed too.

The probe now sends what a buyer sends (`product_id`, `source_hub`), asks the hub's own capabilities before routed ones, and passes on 401
or 402 only. Unpaid work is a finding in every answer shape: HIGH for the hub's own capability, MEDIUM for a routed one, where the
provider's free allowance can look the same. Any other answer is inconclusive. MOMUS 0.2.3 (0.2.2 is on PyPI).

| Real hub code 3.26.9, in process, one capability at $0.05 | Old probe | New probe |
| --- | --- | --- |
| payment on | pass (422) | pass (402) |
| payment off, so the work is given away | **pass (422)** | **finding, HIGH** |

Tests: 21 new, all 21 fail on the old probe. Full MOMUS suite: 582 passed, 1 failed; the old code fails the same one
(`test_histor_uses_identical_gate_and_trust_anchor`: WARDEN's `check-quality-gate.mjs` and HISTOR's copy differ).

**Limit.** This copy has no payment rail of its own and sells nothing: its 42 priced capabilities belong to the oracle family. The 402 it returns is
that provider's, passed through. So a scan of this copy checks the route, not the payment gate of a hub that takes money.

## HISTOR's stale mark, cleared at 05:37 UTC

This copy refused HISTOR (`key_mismatch`) since 20 December 16:31. HISTOR's key is right and the pin was right: for a few minutes of
the log switch HISTOR published another key, which was corrected at 16:44 (`artifacts/histor-v2-takeover-2026-12-20`). A hub keeps such a mark
until an operator clears it; hub and hunt were cleared that day, this copy was missed. HISTOR's Ed25519 key was compared with the pin,
its ML-DSA key too, and `POST /federation/peers/repin` set the same key again. HISTOR is active with 3 capabilities; the manifest went
from 43 to 46. The five public hubs that list HISTOR pin the same key and show it active; uni does not list it.
