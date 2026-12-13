# Router wording, round 2: seven tools the router never listed, 2026-12-12

Owner: «Yes, rewrite all 7», after round 1 (`../router-wording-2026-12-12/`) moved sanctions_screen to the router's
pick for "is this person on a sanctions list" within an hour, with the control tasks unchanged.

## Before

`../glimind-router-2026-12-04/readings/20261212T170040Z-visibility.json` (84 calls, four agent phrasings per tool):
company_lookup, business_days, company_verify, check_server, warden_scan, histor_check and domain_quote were listed
for none of their four phrasings. The other tools of the probe are left as they are and serve as the control.

## The change (same facts, new first sentence)

| tool | now opens with |
|---|---|
| business_days | "Is this date a public holiday or a business day? Answers for a country … or a market …" |
| company_lookup | "Company register lookup: find a company … by registration number (SIREN, organisation number…) or by name, and see whether it is active." |
| company_verify | "KYB check of a supplier, customer or other counterparty before you pay or onboard it: …" |
| check_server | "MCP server security check before you install, connect or trust it, from its address: …" |
| warden_scan | "Scan MCP tool definitions for prompt injection, tool poisoning, exfiltration and credential theft with WARDEN before an agent uses them." (the input instructions of 2026-12-07 follow unchanged) |
| histor_check | "Has this MCP server changed its tools since you approved them? Look it up in HISTOR …" |
| domain_quote | "Check domain availability: is an exact .com, .net or .org domain free to register, and what would one year cost?" |

Why: in the 17:00 reading the tools the router picked for these phrasings open with the question or label itself
("Is this date a public holiday?", "Add a number of business days to a date", "Check domain availability or status",
"Has this MCP server ever silently changed its tools?", "Call this BEFORE installing or connecting any MCP server").

## Rollout

- Gateway: running `src/` equal to main first (`okx-a2mcp:router-wording-20261212`). Overlay of `profiles.js` only
  (`gw-kit/`), image `okx-a2mcp:router-wording2-20261212` = `sha256:774178b4bfa1…`, rolled 18:35 UTC, healthy;
  previous kept stopped as `okx-a2mcp-security-prev-1797100482776742623`. Gateway tests 125 passed (clean copy of main
  with this profiles.js).
- Live: emporion 9, symmartys 9, dev 3, security 5, weather 3, domains 1, x402 1 tools, the seven with the new texts;
  a real business_days call (2026-12-25, DE) answers.
- Statements (`decl-kit/`), issued 2026-12-12T18:35:54Z, all valid by HISTOR's verifier, served bytes equal:

| entry | version | contract | statement |
|---|---|---|---|
| emporion | 1.0.8 | `sha256-9eGQGVy2v1itSkYn…/so=` | `sha256:c60a6aae61ff…6ea5` |
| symmartys | 1.0.8 | same | `sha256:65b5cb0ed0dc…198a` |
| coding-agents | 1.0.2 | `sha256-1lVwqSgc1XAn3w44…BRo=` | `sha256:0e5fcb70cd89…6a90` |
| mcp-security | 1.0.6 | `sha256-TLf8VEbaSyxJz7ID…il+s=` | `sha256:77bdef1df9c5…0650` |
| domains | 1.0.2 | `sha256-whWdHGFYGXIrDHKO…feA=` | `sha256:dda2613a4232…2fc6` |

  Published 18:36:59 UTC from `/opt/mcp-registry/entries-20261212-wording2/`; the registry reads all five as latest
  and active; `deploy/mcp-registry/*` equals what was published. Weather stays 1.0.1.

Rollback: `python3 /root/router-wording2-20261212/rollout_container.py okx-a2mcp --image
okx-a2mcp:router-wording-20261212 --health http://127.0.0.1:9485/health`, then new versions with statements for the
old lists (nothing is deleted from the registry).

## After

Readings after the change are listed below as they are taken.
- 19:34:58 UTC (`20261212T193458Z-visibility.json`, an hour after the publish): 2 of the 7 moved. histor_check
  (question-form opening) is fallback 1 for "history of an MCP server's tools"; domain_quote (label-form opening) is
  fallback 3 for "price to register a .com domain". business_days, company_lookup, company_verify, check_server and
  warden_scan still 0/4. Every phrasing of the 14 untouched tools came back as at 17:00, and the 48 LEI/sanctions
  phrasings (`20261212T193835Z-phrasings8.json`) as at 17:48.
- 2026-12-13 06:47 UTC (`20261213T064727Z-visibility.json`, twelve hours after the publish): histor_check holds
  fallback 1 for "history of an MCP server's tools". domain_quote is out again for "price to register a .com
  domain": it had entered at relevance 0.659, near the cut, and two domain servers new to the six (chill-domains
  list_prices at 0.822 and search_domains, domaindetails domain_pricing at 0.757) pushed it out. The control moved
  too: the untouched eori_check went from fallback 2 to 3 for "EU customs EORI check" and appeared at fallback 5 for
  "check an importer's EORI". Over twelve hours the router's own drift is of the same size as a single marginal
  move, so only a move that holds across readings counts.
