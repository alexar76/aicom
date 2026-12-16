# Router wording, round 3: lead with the facet, 2026-12-13

Owner: «давай переписывай пять оставшихся так», after Agentic Affairs (DEV) pointed out that the two round-2 hits
came where our text said something the competitors' texts don't, and the twelve-hour re-run showed that only the
facet nobody else answers the same way held (history yes, price no).

## Before

`../glimind-router-2026-12-04/readings/20261213T070746Z-round3-before.json` (`round3_probe.py`, 30 calls): six
phrasings for each of the five tools still at zero, the four of `visibility.py` plus two that ask for the facet;
0 of 30 listed.

## The change

| tool | facet the competitors' texts lack | now opens with |
|---|---|---|
| business_days | market calendars (TARGET2, NYSE, LSE) | "Is the stock exchange or TARGET2 open on this date? Market holiday calendars (TARGET2, NYSE, LSE…) as well as the public holidays of a country or one of its regions: …" |
| company_lookup | four registers in one tool (weakest: a competitor covers the same four) | "Is this Czech, Finnish, Norwegian or French company active? One tool for four national business registers: … (ARES, IČO), … (PRH, Y-tunnus), … (Brønnøysund, organisation number), … (SIRENE/RNE, SIREN) …" |
| company_verify | one identifier cross-checked across sources, disagreements shown | "Do a company's records agree? Cross-check … across GLEIF, VIES, its national register (NO, FR, CZ, FI), the OFAC, EU and UK sanctions lists and its domain's registry in one call, and see where they agree and where not: …" |
| check_server | answers without connecting to the server | "Check an MCP server without connecting to it, before you install, connect or trust it: …" |
| warden_scan | allow/block verdict plus a threat list for the server's name and URL | "Allow or block an MCP server's tools before your agent uses them: WARDEN scans their definitions … and checks the server's name and URL against a threat list." (input instructions follow unchanged) |

Market calendars verified in SYMMARTYS (`capabilities.py`: XECB for TARGET2, XNYS, XLON); a live call with
market XNYS answers.

## Rollout

- Gateway: running `src/` equal to main first (`okx-a2mcp:router-wording2-20261212`). Overlay of `profiles.js` only,
  image `okx-a2mcp:router-wording3-20261213` = `sha256:eb1f762b623f…`, rolled 07:12 UTC, healthy; previous kept stopped
  as `okx-a2mcp-security-prev-1797145900962528371`. Gateway tests 125 passed.
- Statements issued 2026-12-13T07:12:56Z, valid, served bytes equal; published 07:13:43 UTC from
  `/opt/mcp-registry/entries-20261213-wording3/`: emporion 1.0.11 (`sha256:be836e583e2a…b365`), symmartys 1.0.10
  (`sha256:00c4e0364742…dacc`), coding-agents 1.0.3 (`sha256:c59b7dca00dd…a605`), mcp-security 1.0.7
  (`sha256:1f7d43510cd5…de02`). `deploy/mcp-registry/*` equals what was published.
- HISTOR: its alert "door no longer matches its signed statement" was already open for symmartys, mcp-security,
  domains (and coding-agents listed as differing) before this round. Every door matches its statement live; HISTOR's
  remote polling is behind (last read of those four doors 2026-12-11 08:45-08:52 UTC; `/api/v1/stats`:
  remotePolling.lastError "failed", 46,593 of 63,787 scheduled reads overdue, mean gap about 30 h, max 65 h).

Rollback: `python3 /root/router-wording3-20261213/rollout_container.py okx-a2mcp --image
okx-a2mcp:router-wording2-20261212 --health http://127.0.0.1:9485/health`, then new versions with statements for the
old lists.

## After

Listed below as taken; a move counts only if it holds across two readings a day apart.
- 08:20 UTC (`readings/20261213T082008Z-round3-after-1h.json`, an hour after the publish): 0 of 30, as before. Whether
  the router had re-read the new texts is not visible (Glimind's server pages show no tool text; in round 1 the
  re-read came within the hour). Competitors exist for the facets too: market_calendar is the pick for "is the NYSE
  open on this date", lookup_by_ico for the Czech ICO phrasing, another server's company_verify for "do this company's
  LEI and VAT records match". The reading a day later decides.
- 2026-12-14 08:20 UTC (`readings/20261214T082019Z-round3-day-later.json`, a day after): no reading. All 30 calls
  ended in HTTP 502 ("error code: 502") after the script's four tries each; glimind.com itself (front page and
  /v1/route without a key) still answered 502 at 10:09 UTC. Nothing can be said about the five tools from this run;
  the day-later reading has to be taken again once Glimind answers.
- 2026-12-14 14:46 UTC (`readings/20261214T144630Z-round3-day-later.json`, the day-later reading taken again once
  Glimind answered; about 31.5 hours after the publish): 0 of 30, no errors. None of business_days, company_lookup,
  company_verify, check_server and warden_scan is listed for any of its six phrasings, the two facet phrasings
  included. Leading with the facet did not get these five into the router's list. Round 3 is closed with no move.
