# Does Glimind take a tool's category from the registry entry's text? 2026-12-12

Owner: «а пока проверь категорию по описанию сервера». Follows the category run of 18:46 UTC
(`../glimind-router-2026-12-04/readings/20261212T184601Z-category.json`): the caller's category filters the
router's candidates, and our sanctions_screen is filed under "data", so a caller that asks with "compliance" never
sees it.

## Design

- Changed: only the registry entry `dev.modelmarket/emporion`, 1.0.8 -> 1.0.9, title "EMPORION — business facts from
  public registers" -> "EMPORION — compliance checks from public registers", description "EU VAT and EORI checks,
  sanctions screening, company and LEI lookup, ECB rates. Free, no key." -> "Compliance and KYB checks: sanctions
  screening, EU VAT and EORI, company and LEI lookup. Free." The tool list is that of 1.0.8 (same contract), so the
  schema-change counter does not move. The router shows our business-facts tools only under emporion, never under
  symmartys, which is why emporion is the one changed.
- Measure: `../glimind-router-2026-12-04/category_membership.py`, eight phrasings that list our tool with no category,
  each asked with no category and with data, compliance, finance, security and payments (48 calls). Five emporion
  tools are the test; tool_list_cost and x402_check (mcp-security) and weather_now (weather) are the control.

## Before (19:40 UTC, `readings/20261212T194025Z-membership-before.json`)

| tool | listed with (accepted categories only) |
|---|---|
| emporion sanctions_screen, vat_check, eori_check, fx_rate, domain_rdap | none, data |
| mcp-security tool_list_cost | none (none of the five) |
| mcp-security x402_check | none, payments |
| weather weather_now | none, data |

fx_rate is not under finance, and the two mcp-security tools sit in different categories, so a category may belong
to a tool rather than to its server; the test shows whether the entry's text moves all five emporion tools at once.

## Change

Statement `sha256:efd04ba63a86…0fff`, issued 2026-12-12T19:42:08Z, valid, served bytes equal; published 19:42:45 UTC
from `/opt/mcp-registry/entries-20261212-category/`; the registry reads 1.0.9 as latest and active with the new title.

Rollback: 1.0.10 with the old title and description and its own statement.

## After

Listed below as taken.
- 20:48 UTC (`readings/20261212T204818Z-membership-after.json`, 65 minutes after the publish): no change anywhere;
  the five emporion tools are still listed under data only, the controls as before. Not a negative result: Glimind
  had not re-read the entry. Its server page still showed "EMPORION — business facts from public registers" and the
  old description, while tool descriptions changed at the door were picked up within the hour. Registry text is read
  on a slower schedule.
- 20:50:56 UTC: emporion 1.0.10 and symmartys 1.0.9 published (`../router-name-2026-12-12/`), titles with the
  current name. The test from here is "registry title and description -> category" together; it is read once
  Glimind's server page shows the new title.
- 2026-12-13 06:42 UTC (`readings/20261213T064234Z-membership-after-reread.json`): Glimind's server pages now show
  "SYMMARTYS (formerly EMPORION) — compliance checks from public registers" and "SYMMARTYS — compliance checks from
  public registers". When they changed is not known: the half-hourly watcher ended with the session that started it,
  before it saw the change. The 48 calls show no move: the five emporion tools are still listed under data only, never
  under compliance; the controls are unchanged. So far the registry title and description do not decide the category.
  Open: whether the router's category lags the page by a cycle (a reading a day later rules that out), or is set once
  when a tool is first indexed, or comes from something else.
