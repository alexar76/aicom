# Hub 3.26.6: the invoke help page names the configured hub, not the Host header · 22 December 2026 UTC

Follow-up to `../hub-3265-invoke-help-2026-12-22`, rolled the same evening.

## What was wrong with 3.26.5

The push gate's Semgrep scan blocked the push of 3.26.5's rollout record, with `raw-html-format` on `hub_routes/pages.py`.
By then 3.26.5 was already live on six hubs: it had been rolled after its unit tests, before main went through the
push gate. That order was the mistake.

The HTML help page on `GET /ai-market/v2/invoke` built its curl line from `request.base_url`, that is from the
request's `Host` header:
- the value was escaped with `html.escape`, so a hostile Host gave no markup;
- the page is served with `Cache-Control: public, max-age=3600`, so it must not echo anything the client chose.

## The fix

- The curl line now uses `config.hub_url`, the hub's configured address. It is the same value as `base_url` in each
  hub's manifest; all six were checked: modelmarket.dev, hub.modelmarket.dev, hunt, uni, hub.attestedmemory.net and
  independentai.network/hub.
- The one remaining interpolation is marked `nosemgrep` with its reason (constants and the configured address,
  escaped).
- New test: a Host of `evil.example"><script>` does not appear in the page.
- Version 3.26.6.

## How it is rolled

Same as 3.26.5:
- one `COPY` layer with `pages.py` and `__init__.py` on the running image;
- `expect.txt` holds 3.26.5's hashes as the "before";
- Independent: venv `hub-3265-20261222` → `hub-3266-20261222`, drop-in with 27 z;
- backups are named `pre-3266`.

## Tests

The commit message of 3.26.6 says "4617 passed". That is wrong. The run ended with 1 failed, 4616 passed and 70 skipped.

The failed test was `test_pipeline_client.py::test_lost_success_is_recovered_without_rpc`:
- it waits with 0.1 s timeouts, and the Mac's load average was 43–75 at the time;
- rerun alone, it passed 2 of 3 times, and its whole file passed 25 of 25;
- it tests `pipeline_client`, which this change does not touch.

## Rollout

| Hub | UTC | Image / venv | Rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev (competing-lab) | 18:21:20 | `modelmarket-hub:3.26.6-20261222` | `modelmarket-hub-security-prev-1797963681649668917` | `modelmarket-hub-pre-3266-20261222T182120Z.db` 2.4M |
| hunt (PG) | 18:21:56 | `hub-3266-20261222:signal-hunt-hub-1` | its `-security-prev-…` container | `signal-hunt-hub-1-pre-3266-20261222T182156Z.dump` 416K |
| uni (factory-vps) | 18:22:43 | `hub-3266-20261222:modelmarket-hub-uni` | its `-security-prev-…` container | `modelmarket-hub-uni-pre-3266-20261222T182243Z.db` 130M |
| hub.attestedmemory.net (PG) | 18:23:06 | `hub-3266-20261222:attested-memory-hub-hub-1` | its `-security-prev-…` container | `attested-memory-hub-hub-1-pre-3266-20261222T182306Z.dump` 488K |
| independentai.network/hub | 18:23:32 | venv `hub-3266-20261222`, drop-in 27 z | `bash indep.sh rollback` (back to `hub-3265-20261222`) | none |
| modelmarket.dev (factory-vps) | 18:24:26, right after a payout run, borrower themis only | `modelmarket-hub:3.26.6-20261222` | `modelmarket-hub-security-prev-1797963867889594882` | `modelmarket-hub-pre-3266-20261222T182426Z.db` 8.2M |

The first copy of the kit to Independent failed (ssh `Connection reset by peer`); the second, a minute later, worked.

## Checks (18:24–18:27 UTC)

- Health 3.26.6 on all six. Restarts 0, no tracebacks. No PoolTimeout on attested; nothing `never released` on
  Independent.
- The payout run after the apex swap finished at 18:25:35 UTC with `success`.
- From outside, on each address: `GET /ai-market/v2/invoke` returns 405 with `Allow: POST`.
- The HTML help page's curl line names each hub's own address even when the request carries
  `X-Forwarded-Host: evil.example`.
- `POST {}` returns 422, and `/customers` returns 301 (hunt 404, as with 3.26.5).
- `verify_live.py`: six OK, 42 checks each (uni 33).
