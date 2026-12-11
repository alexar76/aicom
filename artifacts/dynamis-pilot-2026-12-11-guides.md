# DYNAMIS guides in five languages — held, and a two-minute slip (2026-12-11)

The guides `/use` and `/share` in Spanish, French and Chinese are ready on branch `claude/dynamis-guides`
(commit "dynamis guides in five languages"), tests 28 passed. They are **not in main yet**: another session has
uncommitted edits in the same files in the main checkout (`site.py`, `web/index.html`, `web/site.js`,
`tests/test_server.py`, plus `app.py`, `docker-compose.yml` and ARGUS `market.ts` / `market.test.ts`), so the
cherry-pick refused. It lands once that work is committed.

**Slip, about 08:55–08:57 UTC:** the deploy step copied `dynamis/server` from the main checkout's working tree, not from
committed main, so the relay briefly ran the other session's unfinished changes (a new `catalogue.css` reference, a
reworked `index.html`). Restored at once from `git archive main` (672945ead): `site.py`, `app.py` and `web/index.html` in
the container match main's blobs, `catalogue.css` absent, both providers online, `/healthz` 0.1.2.

Rule taken from it: deploy DYNAMIS only from `git archive <commit>`, never from the main checkout's working tree, which
other sessions edit.

## Landed and live, 2026-12-11

The other session committed its operator console (01ad61b7a, deployed by it as `dynamis-server:operator-01ad61b7a`
from `/opt/dynamis/releases/operator-01ad61b7a`). The guides were cherry-picked on top as main 8b1c07c08 without
conflicts; relay tests 29 passed on a `git archive` of that commit.

Roll: running files compared with 01ad61b7a first (all equal). `/opt/dynamis/server` replaced from `git archive
8b1c07c08`, only the server image tag in the relay's compose changed to `dynamis-server:guides-8b1c07c08` (the
host's `operator-secrets.env` setup kept). Rollback kit: `/opt/dynamis/releases/guides-8b1c07c08/` (compose-before.yml,
ROLLBACK.txt; previous image `dynamis-server:operator-01ad61b7a`).

Checks after the roll: 23 server files in the container equal main's blobs; `/`, `/use`, `/share` and `/{ru,es,fr,zh}/{use,share}`
200, each with hreflang for all five plus x-default and the current language marked; sitemap lists 11 URLs; `/admin` and
`/catalogue.css` 200; healthz 0.1.2 with 2 providers; a chat call through `/market/v1` answered by qwen2.5:7b.

Follow-up the same hour: the Gitea code scan blocked the push (semgrep raw-html-format on the f-strings that built the
language links). The links are now fixed markup in `guide.html` and the route fills in only escaped addresses (main
808d9578f). Relay re-rolled as `dynamis-server:guides-808d9578f` from `git archive`, rollback kit
`/opt/dynamis/releases/guides-808d9578f/`; 23 running files equal main, all guide pages 200 with five hreflang links,
healthz 2 providers. The other session's newer uncommitted edits (operator.py, admin.html, admin.js, tests) are not on
the relay.
