# How often do the tools that websites give browser agents (WebMCP) change?

Rule set before the measurement: under 10 % of sites changed in about two months → the idea of a signed history is closed.
**Result, 19/24 October to 25 December 2026: 26 % of sites with tools of their own (74 of 290, 95 %: 21-31). The idea stays.**

| Group | Changed |
|---|---|
| Sites with their own tools | 74 of 290 = 26 % (21-31) |
| Shopify stores (one rollout by Shopify: `add_to_cart` replaced by `create_cart` / `update_cart`) | 41 of 41 |
| Sites with one shared documentation tool set (`search_docs`, `get_site_overview`, `navigate_page`) | 13 of 14 |
| All | 128 of 345 = 37 % (32-42) |

Among the 74: description rewritten 57, new tool 33, tool gone 20, parameters 14 (a site can be in several rows).
13 of the 345 sites changed the read-only mark of at least one tool; 28 have tools registered by a script from another domain.

## Method
- October state: open pages of the Browser Use directory (scan finished 19 October, some pages re-checked on 24 October). Its open
  pages name 699 of 13,352 sites, the most visible ones of ten categories; 420 were drawn at random, 392 allow reading by robots.txt.
- Today: the same addresses in Chromium with a recorder in place of `modelContext` (`read.cjs`). No tool was called.
- 178 sites with a difference, without tools or unreachable were read a second time; only differences seen both times count
  (two sites rest on one reading). Of those 178, 175 gave the same comparison twice.
- 47 sites are left out: 29 refused or failed, 18 opened without tools (removed, region or sign-in: unknown).
- All 57 rewritten descriptions were compared by eye. Two sites were taken out by hand: one parser leftover, one where only numbers moved.

## Limits
- Not a random draw from all sites with tools: better-known ones. The directory shows about 200 characters of a description and at
  most 60 tools, so later changes stay unseen: the share is a lower bound for these sites.
- The October reading was made by another program from another place; a difference caused by country or language is possible.
- Parameters of HTML forms are not compared (hidden fields are read differently).

Files: `final.json` (verdict per site), `oct2.json.xz` (October), `r1-a.json.xz`, `r2-a.json.xz` (today, whole descriptions and
schemas), `oct.py` (needs `pre.py` from `../markup-price-2026-12-25/`), `cmp.py`, `final.py`.
