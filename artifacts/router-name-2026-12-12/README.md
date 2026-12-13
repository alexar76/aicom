# The current name on the registry entry the router shows, 2026-12-12

Owner: «emporion 1.0.9 — какой эмпоион? у нас давно симартис!», then «да, вариант 1 после замера».

EMPORION was renamed SYMMARTYS on 2026-10-29. The registry keeps `dev.modelmarket/emporion` (first published
2026-10-20; a registry name cannot be renamed) next to `dev.modelmarket/symmartys` (2026-12-03); both point at the same
door (`PROFILE_ALIASES = { emporion: "symmartys" }` in okx-a2mcp). In every Glimind reading of 2026-12-12 the router
showed our business-facts tools only under emporion, never under symmartys, so agents saw the old name; the category
test of 19:42 had even put "EMPORION — compliance checks…" in its title.

Option 1 (chosen): keep the entry, carry the current name in its title. Option 2 (deprecate emporion so that Glimind
falls back to symmartys) was not taken: the router's picks for sanctions, rates, RDAP and VAT exist only under
emporion today.

| entry | version | title | statement |
|---|---|---|---|
| emporion | 1.0.10 | SYMMARTYS (formerly EMPORION) — compliance checks from public registers | `sha256:fdd1f4ed19ae…36f3` |
| symmartys | 1.0.9 | SYMMARTYS — compliance checks from public registers | `sha256:ce3df289385f…8bc3` |

Both: description "Compliance and KYB checks: sanctions screening, EU VAT and EORI, company and LEI lookup. Free.";
tool lists unchanged (contract `sha256-9eGQGVy2v1itSkYn…/so=`), so the schema-change counter does not move.
Statements issued 2026-12-12T20:50:14Z, valid, served bytes equal; published 20:50:56 UTC from
`/opt/mcp-registry/entries-20261212-name/`; the registry reads both as latest and active with the new titles.

Rollback: a later version with the previous title and description and its own statement.
