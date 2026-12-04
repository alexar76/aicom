# Door wording, parameter descriptions and package_check for a bare name (owner, 2026-12-04: «Yes, do 1–3»)

From the outside-signals sweep of 2026-12-04 (`PromoMaterials/outreach/outside-signals-2026-12-04.md`):

1. Glimind's agent router (`GET https://glimind.com/v1/route?task=…`, an embedding match on tool descriptions and
   then health) chose none of our tools for six tasks they cover, and made no call to us in 14 days. The tools it
   chose open with the task in plain terms. Ours opened with a question.
2. Glimind graded the business-facts door B 84 (the other doors A 95–96): 12 parameters in six tools had no
   description. Those tools had the most `incomplete_input` refusals (15 of 37 calls in the 11 hours after the
   2026-12-03 rollout).
3. `package_check` on the coding-agents door refused 2 of its first 3 outside calls: a bare package name, which the
   hearth's agent refuses ("say which registry"). The caller saw it as `hearth_error` with JSON inside a string.

## Change (main `b605bc51d`, Gitea the same)

- `okx-a2mcp/src/mcp/profiles.js`: the gateway's own wording of SYMMARTYS's nine tools, said as the task (same facts;
  `symmartys-tools.json` stays SYMMARTYS 0.6.0's text as read). It also adds descriptions for the 12 parameters,
  only where the provider gave none; their meaning was read from `symmartys/sanctions.py` and `lei.py`.
  `check_server` and `package_check` now open with the task as well.
- `okx-a2mcp/src/hearth.js`: `packageRegistries()` chooses the registry from the spelling (`==` → PyPI; `@` → npm)
  and asks both for a plain name, in one answer with each registry's signed result. The free budget counts both
  calls. A hearth refusal carrying the agent's JSON as text is shown as the agent's words (`refused_input`).
- Gateway tests: 117 passed (three new).

## Rollout

- Gateway `okx-a2mcp:prod-20261204-b605bc51d` (`deploy.sh`, health checked), started 05:46:26 UTC. Previous kept stopped as
  `okx-a2mcp-prev` (`prod-20261203-bb8d27ff3`). The counters of 12-03 18:07Z → 05:44Z were saved before the restart.
- Checked live: every door tool has a description on every parameter. `package_check` results, with the verdict per
  registry:

  | Input | npm | PyPI |
  |---|---|---|
  | `left-pad` | caution | ok |
  | `lodash` | ok | ok |
  | `requests` | suspicious (the npm namesake is one edit from `request`) | ok |
  | `definitely-not-a-real-pkg-zz9` | not_found | not_found |
  | `left-pad@1.3.0` | caution | not asked |
  | `requests==2.31.0` | not asked | caution |

## Declarations and registry (same method as `../addon-declarations-2026-12-03/`, kit copied)

Issued 2026-12-04T05:48:09Z (apex clock), valid 180 days. Each contract digest equals the one HISTOR computes for
the same live tool list (`prepare` refuses otherwise). Signed on the apex host with `/opt/mcp-registry/key.pem`
after `sign.sh` matched it with the published record. `assemble`: valid, all four.

| Entry | Version | Tools | Contract digest | Declaration hash |
|---|---|---|---|---|
| dev.modelmarket/coding-agents | 1.0.1 | 3 | `sha256-cOZu3X4V7O8vE9F1MBWCHZe0P/DP3yiBd9oFAiKcvvk=` | `sha256:a68ac82c…6d98` |
| dev.modelmarket/mcp-security | 1.0.3 | 5 | `sha256-npl6E5gZuHICECBTUsY1pUPk91VNGRthtHJa/mMnowM=` | `sha256:52c9bbcf…6f3a` |
| dev.modelmarket/emporion | 1.0.3 | 9 | `sha256-BJTkxH4CRNA96z1bjVF+VW0Wl67sG6ymLoh/VVQl0/0=` | `sha256:e8cd56fc…abad` |
| dev.modelmarket/symmartys | 1.0.3 | 9 | the same as emporion | `sha256:2e6fec89…4aec` |

- Served by `serve.sh install` (the nginx location exists since 2026-11-28; the conf before this round is kept as
  `/root/addon-declarations-20261204/modelmarket.dev.before-20261204`). Read back: 200, `application/json`, the same
  bytes.
- HISTOR's listing check (`histor.signed_declaration.check`) on the four manifests against the live files: verified,
  all four. `mcp-publisher validate` (1.8.9): valid.
- Published from `/opt/mcp-registry/entries-20261204/` (HTTP domain login for modelmarket.dev). The registry reads
  each back as latest and active, with its pointer. weather and domains stay 1.0.1. `deploy/mcp-registry/*/server.json`
  now equal what was published.

## First readings after the rollout (05:51–05:55 UTC)

- Glimind readiness, dev.modelmarket/symmartys: **A 94** (B 84 before), re-audited 05:50:56Z.
- Glimind router: "check if an npm package is malicious" now lists `dev.modelmarket/coding-agents/package_check`
  among the fallbacks (not listed before). The tasks "validate EU VAT number", "look up a company LEI", "domain
  RDAP whois lookup" and "sanctions screening of a name" do not list our tools yet. Read again after Glimind's next
  daily pass.
- HISTOR `/declared` still showed the 1.0.2 statements (checked 05:06Z, before the publish). It picks up the new
  versions with its next registry sync and re-read of the doors.

## Rollback

- Superseded the same morning by the recheck round (`../addon-declarations-2026-12-04b/README.md`): the gateway now
  runs `prod-20261204-8e33b74a8`, and emporion/symmartys are at 1.0.4. The rollback steps are there.
- Registry: a later version without the pointer withdraws a declaration. Nothing is deleted from the registry.
