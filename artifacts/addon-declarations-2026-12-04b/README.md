# Recheck of the 2026-12-04 door change (owner: «перепроверь»)

Re-read the whole diff of `b605bc51d`, checked the new texts against the SYMMARTYS code, and re-ran the tests from a
clean copy of main (117 passed). Then checked every door live, along with the counters since the restart, the
registry, HISTOR and Glimind.

## Found and fixed (main `8e33b74a8`, Gitea the same)

1. **business_days with neither country nor market.** SYMMARTYS's schema gives `country` a default of DE, but
   SYMMARTYS refuses such a call ("give either country … or market"), and the hub passes the refusal on as a server
   error. Reproduced live with empty arguments. All six business_days calls that failed on 2026-12-03/04 were counted
   as `upstream_failed`, and each spent a hub call. Two of them came after the morning's deploy, from a caller that
   tried every tool twice (arguments are not recorded). The door now answers such a call itself as
   `input_required`, with SYMMARTYS's own requirement, and does not ask the hub. The aliases `cc` and `country_code`
   still name the country.
2. **Two parameter texts.** `list_year` adds the year's holidays to the answer and does not replace the date check
   (`workdays.py`): "also list …" instead of "… instead". For `threshold`, a score of 1.0 means the names match
   exactly once case, punctuation and word order are set aside (`sanctions.py`, `names.py`).
3. **Hearth error code.** An `error` field holding a sentence or JSON was taken as the code. Now a code must be a
   short lowercase word; anything else goes into the message. Today's live hearth answer (JSON in `detail`) was
   already handled: `npm:Bad Name` → `refused_input`, "not an npm package name: Bad Name".

Gateway tests: 119 passed (two new).

## Rollout

- Gateway `okx-a2mcp:prod-20261204-8e33b74a8`, started 06:29:02 UTC (`deploy.sh`, health checked). Previous kept
  stopped as `okx-a2mcp-prev` (`prod-20261204-b605bc51d`, the morning version).
- Live: `business_days {}` → `input_required` "send country (ISO 3166 alpha-2, e.g. DE) or market (…)"; both texts
  as above; `package_check left-pad` → npm caution, PyPI ok.
- emporion and symmartys: new addon-declaration/0.2 statements, issued 2026-12-04T06:29:35Z, version **1.0.4**,
  contract `sha256-8qXJ1EbqKD3bvgE6q+YGrwX7ULWjEVd8SRg4bmmPenI=` (equal to HISTOR's computation), declaration hashes
  `sha256:9ff51fb4…c10f` (emporion) and `sha256:b9ed1530…ca54` (symmartys). HISTOR's verifier: valid. Listing check:
  verified. Served bytes: equal. `mcp-publisher validate`: valid. Published from
  `/opt/mcp-registry/entries-20261204b/`; the registry reads both back as latest and active.
- The live tool-set digest of each changed door equals its latest statement: coding-agents 1.0.1, mcp-security 1.0.3,
  emporion 1.0.4, symmartys 1.0.4. weather and domains stay 1.0.1.

## Checked and fine

- Container files `src/hearth.js`, `src/mcp/profiles.js`, `src/mcp/server.js` and `symmartys-tools.json` are equal to
  main (morning deploy).
- All six doors answer initialize and tools/list. The 2026-07-28 path (`server/discover` with headers) works.
  check_server, find_server, tool_list_cost and the `/a2mcp/package-check` route (bare name → both registries)
  answer. `/tools/`, `/tools/mcp`, `/tools/privacy` and `/.well-known/x402` answer 200. Unpaid
  `/x402/histor-check` answers 402. The gateway logged no errors. Memory use 145 MiB of 448.

## Still open (not errors in this change)

- HISTOR `/declared` showed emporion and mcp-security 1.0.3 as "differs" at 06:24 UTC, against its last reading of
  the doors (2026-12-03 22:20Z, before the deploy). Its re-read queue had 19,284 overdue servers, with a mean gap of
  16.6 h. The mark clears when it re-reads them.
- Glimind: emporion and symmartys are A 94 (B 84 before), mcp-security and coding-agents A 95, weather and domains
  A 96. Router at ~06:25 UTC: `package_check` 5th for "check if an npm package is malicious". None of our tools for
  VAT, LEI, RDAP, sanctions, ECB rates or business days. Its index may refresh daily; read again tomorrow.
  `/v1/prepare` beyond one call needs a Glimind key (not created).
- SYMMARTYS's own schema (the default of DE, the GB mention): fixed the same morning in SYMMARTYS 0.6.1, see
  `../addon-declarations-2026-12-04-sym061/README.md`.
- `/x402/package-check` answers like the free service (`input_required` without a body). The route code (`app.js`) is untouched by these commits.

## Rollback

- Superseded by the third round (`../addon-declarations-2026-12-04-sym061/README.md`); the rollback steps are there.
- Registry: a later version without the pointer withdraws a declaration. Nothing is deleted from the registry.
