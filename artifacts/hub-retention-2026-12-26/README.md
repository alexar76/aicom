# Hub: visitor addresses and free-call counters get an end date · 26 December 2026 UTC

Owner: «введи и напиши» (retention in the hub, then the privacy text). Three files on top of `hub-dns502`; version stays 3.26.9.

- `sandbox_trials.py`: `purge()` deletes free-call counters untouched for 15 days and addresses of the per-address limit older than
  an hour. In `lifetime` mode lifetime counters stay, since deleting one hands the allowance out again.
- `hub_lifespan.py`: runs it at start and every 10 minutes. Before, addresses went only when the next free call was written.
- `mcp_gateway.py`: uvicorn's lines say `-` where the caller's address was. nginx in front still logs it (15 days).
  `AIMARKET_LOG_CLIENT_ADDRESS=1` keeps it in the hub's log for an operator without a proxy.

Tests: new ones in `test_trial_quota_window.py` and `test_mcp_api_key.py`; whole suite in four parts, 4,887 passed. Two failures and
three errors, all `No module named 'aimarket_agent'`, are the same on the code before the change. `smoke.py` runs offline, passes on
the new image and must fail on the old one (`build.sh` checks both).

## Rollout

modelmarket.dev only (container `modelmarket-hub`), switched 10:59:40 UTC right after a payout run, with THEMIS in its namespace. Rollback:
`modelmarket-hub-security-prev-1798282779629036455`. Host copy of the kit: `/root/hub-retention-20261226`.

After: three files equal main; health ok, restarts 0, no tracebacks; `ai-market.json` 27,978 bytes as before; `POST /invoke {}` 422; next payout run
11:00:43 success. Free-call rows: lifetime 79 to 0, windowed 631 to 67 (oldest 11 December), addresses 1 to 0. Every request line shows `-`.

**Left out:** hub, hunt, uni, attested, Independent and MOMUS's copy still run the code before this; the policy does not cover them. They get
the change with the next hub release. The new text in `okx-a2mcp/src/mcp/pages.js` (tools privacy page) is in main, not running.

**Still open:** 53 stopped `modelmarket-hub*-security-prev-*` containers (7 to 26 December) keep 1.6 million log lines with addresses, our own
monitors included. They are rollback copies, so they wait for the owner's word. SKOPOS never deletes `port_knock_events` (addresses, since 27 September).
