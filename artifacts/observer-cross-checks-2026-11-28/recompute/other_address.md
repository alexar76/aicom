# Two "disagreements" that are one read counted at the wrong address

CrawlCheck's change event carries the digest before the change with the time of that earlier read
(`tools_jcs_sha256_before`, `previous_read_at`) and one `url`, the address the listing has at the time of the event.
HISTOR's comparison made a row for the earlier read with that `url`. When the registry listing moved to another
address between the two reads, the earlier read's digest was set beside HISTOR's record of the new address.

| Listing | Earlier read | Its real address (CrawlCheck's own event of that day) | Address on the later event | HISTOR at the real address |
|---|---|---|---|---|
| com.evidentagents/reviews | 2026-11-14T21:05Z, 29 tools, `sha256-YGHecV5b…` | https://evidentagents.com/mcp | https://evidentagents.com/mcp/check (registry version 0.19.0, published 2026-11-09, lists both) | the same digest, 29 tools, read 52 times |
| com.odilelabs/gate | 2026-11-16T18:37Z, 30 tools, `sha256-SAM+K0Ql…` | https://gate.odilelabs.com/mcp | https://gate.odilelabs.com/mcp/setup (registry versions 1.8.0 and later, published 2026-11-14) | the same digest, 30 tools, read 46 times |

Both reads also have their own row at the real address, verdict `agree`. In all, 9 reads of 7 to 28 November appear
under two addresses of one listing (`other_address_query.sql` and the list in `results.json`); the count keeps the row
that was compared first and drops the later one.
