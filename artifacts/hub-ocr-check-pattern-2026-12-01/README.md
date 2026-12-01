# OCR code-check header names its rule, modelmarket.dev, 2026-12-01

Why: Junfeng Zhou (DEV comment 3n885 under "What an eSIM checkout and a paid OCR call taught us about agent payments",
1 Dec 02:57 UTC) asked that the header name the pattern that failed, so a log reader sees which rule fired without the
request.

## Change (main 27b0fcbd3)

`X-ModelMarket-OCR-Code-Check` now carries the label and format the caller sent, after the status:
`{"status":"format_mismatch","label":"Sample code","format":"LDLD","positions":[2]}` (before:
`{"status":"format_mismatch","positions":[2]}`). Same for match, missing, ambiguous, length_mismatch. The OCR body is
still passed through byte for byte. `json.dumps` keeps the header ASCII (label: printable, ≤80, no colon). The
`code_check` description in the search card says so.

Tests: tests/test_halowerk_ocr.py 6 passed (header compared as exact bytes); `-k "ocr or halowerk or external or apex
or mcp_gateway"` 78 passed, 5 skipped.

## Rollout (server UTC)

| hub | switched | DB backup | rollback |
|---|---|---|---|
| modelmarket.dev, factory-vps `modelmarket-hub` (+ THEMIS) | 2026-12-01 04:29:3xZ, right after the 04:29:32Z payout run, borrowers = themis | `/root/hub-backups/modelmarket-hub-pre-ocrcheck-20261201T042932Z.db` (6.8M) | `cd /root/hub-ocrcheck-20261201 && python3 rollout_container.py modelmarket-hub --rollback` (previous container `modelmarket-hub-security-prev-1796099373701605840`) |

Image `modelmarket-hub:ocr-discovery-340208166-ocrcheck-20261201` FROM the running `ocr-discovery-340208166`;
`build.sh` checked the running halowerk_ocr.py / external_services.py equal main f6b08983e and no container-only files.
Env carried over (AIMARKET_A2A_FEATURED_SKILLS kept), nothing set. Smoke in the image (no network): the AOB7 case gives
the exact header above. Other hubs: not rolled (the HALOWERK pilot route is apex only).

## Checks after

- healthy, 0 restarts, no tracebacks; THEMIS healthy; next payout run `success`; health 200, agent card 200.
- Running files = main 27b0fcbd3 (sha256 53dca3df5a09, 47af184a63be).
- Public `/ai-market/v2/search?intent=HALOWERK OCR` card: the `code_check` description names the label and format.
- Not checked: a paid call with `code_check` (it would spend 0.006 USDC and add a row to the HALOWERK pilot counts).
