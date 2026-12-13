# Router wording test: LEI and sanctions descriptions, 2026-12-12

Owner: «сделай правку описаний для LEI и санкций», then «максимально используй этот кейс и уже потом ему ответим с
результатами». Started from two DEV comments on the router post (Abdullah Naseer: did the npm slot hold; Agentic
Affairs: probe several phrasings per task before another round of description changes).

## Design

- One fixed set of eight phrasings per task, six tasks, 48 router calls per reading
  (`../glimind-router-2026-12-04/phrasings.py`, free Glimind key on the operator's Mac only).
- Changed: `lei_lookup` and `sanctions_screen` (business-facts door, registry entries emporion and symmartys).
- Control: VAT, npm, RDAP and weather are left as they are. A move there between two readings is the router's own
  drift, not ours.
- Baseline before the change: `../glimind-router-2026-12-04/readings/20261212T164104Z-phrasings8.json`.

| task | listed | pick |
|---|---|---|
| LEI (changed) | 0/8 | 0 |
| sanctions (changed) | 0/8 | 0 |
| VAT (control) | 2/8 | 0 |
| npm (control) | 2/8 | 0 |
| RDAP (control) | 1/8 | 1 |
| weather (control) | 1/8 | 1 |

The daily single-phrasing readings of 6-11 December (`../glimind-router-2026-12-04/readings-daily/`) and those of
5 and 12 December show the same answer every day for the original six phrasings: only npm lists ours, fallback 4.

## The change (same facts, new order)

- lei_lookup: "LEI lookup in GLEIF's public register: find a company's Legal Entity Identifier (LEI) by its legal
  name (ranked candidates), or look up an LEI code to see the legal entity and who owns it, its direct and ultimate
  parent entities. …" (was "Look up a Legal Entity Identifier (LEI) in GLEIF's public register, or find a company's LEI
  by its legal name …"; the parents were named only at the end).
- sanctions_screen: "Sanctions screening (KYC/AML) of a person, company, vessel or aircraft name, or of a crypto wallet
  address: is it on OFAC's SDN list (with about 500 digital-currency addresses), the EU or UK sanctions lists, or a UN
  designation they carry (each hit with its UN number)? …" (was "Screen a name (a person, company, vessel or aircraft)
  or a crypto wallet address against public sanctions lists: …").

Why: the tools the router picks for these tasks open with the task label ("Sanctions screening against…", "LEI Lookup:
GLEIF legal-entity record", "Who owns whom…"); ours carried the same words later in the sentence.

## Rollout

- Gateway: before, every file of the running `src/` equalled main (`okx-a2mcp:x402-door-20261212`). Overlay FROM the
  running image with only `profiles.js` (`gw-kit/`, expect.txt checked before and after the build), image
  `okx-a2mcp:router-wording-20261212` = `sha256:661cee341865…`, rolled 16:44 UTC with `rollout_container.py`, healthy.
  Previous kept stopped as `okx-a2mcp-security-prev-1797093822423937843`. Gateway tests 125 passed (clean copy of main
  with this profiles.js and the main checkout's node_modules).
- Live: emporion and symmartys list 9 tools with the new texts; security 5, weather 3, domains 1, x402 1, dev 3 as
  before; real calls of lei_lookup (5493001KJTIIGC8Y1R12) and sanctions_screen answer.
- Statements (`decl-kit/`): contract `sha256-6VKm+Cf8RZh2LhzPtweuZ4TvOB9t4V04WPHu03mljAc=` (equal to HISTOR's
  computation), issued 2026-12-12T16:45:05Z; emporion `sha256:74e718765a86…9c83`, symmartys `sha256:79fd2e61015e…85d4`;
  HISTOR's verifier: valid; served bytes equal. Published 16:45:58 UTC from
  `/opt/mcp-registry/entries-20261212-wording/`; the registry reads both as 1.0.7, active. `deploy/mcp-registry/*`
  equals what was published. Glimind's readiness note counts this as two more schema changes.

Rollback: `python3 /root/router-wording-20261212/rollout_container.py okx-a2mcp --image okx-a2mcp:x402-door-20261212
--health http://127.0.0.1:9485/health`, then a 1.0.8 statement for the old list (nothing is deleted from the
registry).

## After

Readings after the change are listed below as they are taken.

- 16:46:53 UTC (`20261212T164653Z-phrasings8.json`, two minutes after the registry publish): all 48 answers list ours
  exactly as the baseline (LEI 0/8, sanctions 0/8, controls unchanged). Glimind's readiness is stored once a day
  (symmartys 94 on 10-12 December) and shows no tool text; its only requests to our doors are `SentinelOracle/0.1`
  liveness checks (497 on the business-facts doors in today's nginx log), so when it re-reads a description is not
  visible from our side.
- 17:48:53 UTC (`20261212T174853Z-phrasings8.json`, about an hour after the publish): the router holds the new
  text. For "is this person on a sanctions list" the pick is now `dev.modelmarket/emporion` `sanctions_screen`,
  similarity 0.663, relevance 0.878; before, the pick there was another `sanctions_screen` at 0.634 / 0.860, and ours
  was not among the six. Sanctions 1/8 (1 pick), LEI still 0/8. The four control tasks are unchanged in all 32
  phrasings, so the move is ours, not drift. Glimind re-read the description within the hour (between 16:47 and
  17:49 UTC).
