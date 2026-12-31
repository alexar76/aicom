# Factory: federated search and invoke connect to the checked address · 26 December 2026 UTC

Owner: «Выкатить на фабрику».

`aicom-app-1` on factory-vps runs `factory-fedguard-20261226:app` since 14:18 UTC: one layer with four files from main over the image of
21 December (`factory-queries-20261221:factory3`).

| File | Why |
|---|---|
| `web/backend/api/ai_market_protocol_v2.py` | the fix, `b80ffd2c3`; also brings `71b4b32cc` (30 November): an error of the hub reaches the client without its text |
| `aimarket_hub/outbound_http.py` | the guard the fix calls |
| `aimarket_hub/dns_limits.py`, `aimarket_hub/oracle_paid_tier.py` | what the guard needs; both are new in the image |

## Found before the roll

The factory's image carries the hub package 3.7.0, which has no `prepare_safe_request_async`. With the first file alone every federated
call would have been refused: safe, and useless once the feature is on. On a copy of the factory's own code the 26 tests of the fix gave
12 passed before, 18 with the one file, 26 with the four. The rest of the hub package stays at 3.7.0; its modules that the factory uses import.

The repair loop's guide tells the model to call this same helper because the file "already imports the package". In the image that was not
true until today: the checkout of main and the running image are two different versions of the hub.

## Checked

- The smoke check passes in the new image and fails in the old one; nothing had been changed inside the old container.
- In the running container, with the feature switched on for one test process only: a search through the live hub gives 5 matches; with an
  internal address the answer is `federation_url_unsafe` and nothing is sent.
- `/api/health`, the start page, the ordinary search and `/.well-known/ai-market.json` answer 200. Both workers run.
- At start the log names 14 products stranded in `DEV_FIXING` "for 61009 min", which is since 14 November 05:29 UTC, the day the factory's
  data was restored. The line is written once per start, and the time comes from the factory's own data, so it is not from this roll. The
  director's `health=critical` (completion rate 30 %) was not compared: the old container's log is not kept.

Federated search stays off (`AIMARKET_WIDGET_FEDERATE_SEARCH` is not set). No paid call was made.

Left out: `aicom-diagnostics` has the same old file but does not serve it. The other files of the factory that lag behind main were not compared.

## Rollback

On the server: `/root/factory-fedguard-20261226/roll.sh rollback`. The previous container is kept, stopped, as
`aicom-app-1-security-prev-1798294682514663693`.
