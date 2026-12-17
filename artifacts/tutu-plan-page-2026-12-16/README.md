# Tutu JP-1-7 restored on both ModelMarket hubs, 16 December 2026 UTC

Main e7843038a fixes the [failure reproduced earlier](../transcription-landing-2026-12-16/provider-review.md). Tutu's public MCP returns plan_page_url tagged src=mcp and no longer declares a src argument. Validate the public plan's URL, destination, source and terms first, then construct the agreed Tutu link with src=aimarket. Legacy buy_url is still accepted with its strict checks. Invalid links do not fall back. The terminal previously expected two query parameters and rejected every tagged mmq link. It now checks the 16-hex reference against quote_id and shows the plan link in five languages. A plan link is an invitation to review terms at Tutu.

## Build and switch

Both instances of modelmarket-hub matched the parent of e7843038a for tutu_esim.py and both copies of terminal-home.html and hub-ui-i18n.json. Verified those five paths in the replacement image and after switching. Built on each running 3.23.0 image with network disabled. No migrations or environment changes. Local tests passed in aimarket-hub with `.venv/bin/python -m pytest -q tests/test_tutu_esim.py tests/test_catalog_hygiene.py tests/test_terminal*.py` (69) and `node --test tests/terminal*.test.cjs` (29). Each new image also passed a standalone fixture check.

Both hosts retain /root/hub-tutu-20261216, the new tag hub-tutu-e7843038a:modelmarket-hub, original tag hub-3230-bindpay-20261214:modelmarket-hub and database backups in /root/hub-backups. For rollback from that kit use the old tag with roll_apex.sh on factory-vps, or roll_hub.sh modelmarket-hub OLD_TAG http://127.0.0.1:9083/ai-market/v2/health on competing-lab. Check running versions and subsequent changes first.

| Host | Backup | Previous container |
|---|---|---|
| competing-lab | modelmarket-hub-pre-tutu-20261216-20261216T114337Z.db | modelmarket-hub-security-prev-1797421418199667987 |
| factory-vps | modelmarket-hub-pre-tutu-20261216-20261216T114503Z.db | modelmarket-hub-security-prev-1797421505083484824 |

## Live checks to exclude from business metrics

Chromium clicked Get a quote. HTTP 200 with no-store, 3.49 USD, plan JP-1-7, link src=aimarket and mmq equal to quote_id. Verified both quote IDs with outcome ok in the respective local databases.

- [hub.modelmarket.dev at 390 px](tutu-hub.modelmarket.dev-390.png), 11:44:09 UTC, f61073eb2ed8bfd7.
- [modelmarket.dev at 1440 px](tutu-modelmarket.dev-1440.png), 11:45:30 UTC, 3d3608f43f161784. The linked Tutu page served the expected Japan plan at the same price.

Both hubs and THEMIS healthy with zero restarts. No purchase or payment was made. Tutu order attribution still needs reconciliation with the provider's export.
