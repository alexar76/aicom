# ca.bakhour/profitcollector: the 25-tool list seen by us, 2026-12-04

Server `https://mcp.bakhour.ca/mcp` (HISTOR id `a5dc1bbcd9111e97`). Since 12 November CrawlCheck and mcpcost had
sometimes read 25 tools where HISTOR always read 31 (thread with CrawlCheck:
`PromoMaterials/outreach/warm-circle-2026-11-28/10…18`). On 2026-12-06 CrawlCheck wrote that it holds no stored
record of the 25 on 3 December; its only stored 25-tool read is 2026-11-22T00:38:28Z.

## What our own reads recorded (UTC)

| when | reader | result |
|---|---|---|
| 12-04 09:31:27 | HISTOR | 31 tools, `sha256-Zu1gAwMYXklDyRep0EeS1jR4q+VWynQSJuRSDTRzjk4=` (last 31) |
| 12-04 14:37:24 | observe run | 31, same digest (last 31 of 97 since 12-02 15:09) |
| 12-04 15:07:06, 15:37:12 | observe run | Cloudflare 502 `origin_bad_gateway` |
| 12-04 16:07:06 | observe run | **25 tools**, `sha256-QWKUVxFHm1/fq/fmbggQkJDiAP5esGlcTQ+3hz5uJIw=` |
| 12-04 16:37:06 | observe run | 502 |
| 12-04 16:40:24 | HISTOR | **25 tools**, same digest; stored as change 274530 |
| 12-04 17:07:18 | observe run | **25 tools**, same digest |
| 12-04 17:37:13 → 12-06 19:07:18 | observe run | 502 on all 100 checks |
| 12-05 00:27:12 → 12-06 19:20:03 | HISTOR | 502 on all 4 reads |

The 25-tool digest equals CrawlCheck's 12 November record. Split against the 31: 24 shared,
`post_media_video_generate` only in the 25, seven only in the 31 (`post_freshdep_scan`, both `post_quebec_invoice_*`,
three `post_security_repo_risk_report_*`, `post_x402_service_trust_report`). HISTOR's diff also shows 8 shared tools
with shorter descriptions in the 25. These descriptions have no pointers to the other tools, and `post_media_image_convert`
is described only as "Media Image Convert". It looks like an earlier build answering while the main origin fails.
That is an inference; only the operator (`info.contact` sami@bakhour.ca in api.bakhour.ca/openapi.json) can confirm.

## CrawlCheck SDK behaviour seen in the same checks

In both 25-tool checks the continuity record is `response_malformed` ("the tool list could not be parsed") with no
`baseline`/`observed`. Our `listTools` on the same wrapped client, about a second later, parsed all 25. In
`@crawlcheck/sdk` 1.16.0 `dist/mcp.js` (the same in 1.16.2, read from unpkg on 12-06), the wrapper's own tools/list in
connect threw. `catch` → `list = []`, `bad = true` → `afterConnect(null)` → `continuityCheck(lock, null)` →
`response_malformed`. The error is not kept. The decision for the host was `require_confirmation` at 16:07 and `block`
at 17:07.

## Files

- `observe-runs-2026-12-04T1430-1810.jsonl`: run lines of the observe trial (my-vps
  `/var/lib/crawlcheck-observe-20261202/records/runs/profitcollector.jsonl`), 14:30–18:10.
- `observe-records-2026-12-04T1430-1810.jsonl`: CrawlCheck continuity records for the same span.
- `histor-server-a5dc1bbcd9111e97-2026-12-06T1925Z.json`: HISTOR `GET /api/v1/servers/a5dc1bbcd9111e97` at 19:25Z
  (timeline, change 274530 with the diff, labels).
