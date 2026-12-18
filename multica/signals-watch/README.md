# Outside signals for the Multica agent «вжик»

Three daily checks the owner asked to hand to вжик on 2026-12-03: who mentions us, whether what outside pages read
from our public API is still there, and which listings are behind a release.

- `collect.py` — the deterministic half (Python 3 standard library). It runs on the Multica host itself, not in the
  agent's sandbox, so the agent's egress allowlist and credentials stay as they are. Sources: GitHub search and the
  threads we take part in (unauthenticated), followers and forks, Hacker News, comments under our DEV.to posts,
  HISTOR's public answers (documented fields, addresses outsiders fetch, the fields a known outside page reads), npm,
  PyPI, the official MCP registry and the GitHub mirrors. It writes `facts.md` and `facts.json` into the agents'
  tools folder (root-owned) and keeps what it has already reported in `/var/lib/aicom-signals/state.json`.
  A source's first reading is its baseline: nothing in it is reported as new.
- `instructions.ru.md` — the run prompt of the autopilot «Внешние сигналы» (daily 08:10 UTC, agent вжик): read the
  facts, write the summary, send Telegram only when there is something new (and the full list of stale listings on
  Mondays).
- `aicom-signals-collect.service` / `.timer` — 07:40 UTC daily on the host.
- `test_collect.py` — `python3 -m unittest multica/signals-watch/test_collect.py`.

## Referring sites from the web hosts' logs

A page on someone else's site that links to ours is visible only in our own access log (as the Referer of a visit);
a publisher's badge, an outside page built on HISTOR's API and an automatic copy of our articles were found that way
on 2026-12-03. Since that day it is read daily:

- `referrers.py` runs on each web host (`aicom-referrers.timer`, 07:20 UTC; the HISTOR host and the host of
  modelmarket.dev) over the finished UTC day and writes `/var/www/aicom-referrers/referrers.json`: the referring page
  without its query string, the path of ours it led to, the number of visits, and visits from search and answer
  engines counted apart. The log does not leave the host; the summary has no client addresses, user agents or query
  strings. Left out: our own sites and servers, crawlers by user agent, scanner clients (ten or more requests in the
  day, half of them answered 4xx — they forge the Referer), and requests that were not a visit.
- nginx serves the summary at `/.aicom/referrers.json` to the collector's host only (`aicom-referrers.nginx.example`;
  the real snippet is host-local because it names an address, and the site includes it with an optional mask).
- `collect.py` reads both summaries (`SIGNALS_REFERRER_URLS` in the unit). A site is news once, the first time it
  appears for a host (key `ref:<our host>:<their hostname>`); the search counts are a line of numbers, never news.
  A summary more than two days old is named among the sources that did not answer — the host's timer has stopped.
- `install_referrers.sh <site> <nginx site file> <ssh arguments…>` installs a host (addresses come from the
  environment and stay on the host in `/etc/aicom-referrers.env`); `nginx_include.py` adds the include line.
- `test_referrers.py` — `python3 -m unittest multica/signals-watch/test_referrers.py`.

## Portal funnel from the modelmarket.dev host's log

Owner, 2026-12-17: a daily line by entry channel and seller, so that nobody has to read the numbers over ssh.

- `services/guides/funnel.py --yesterday --json …` runs on the modelmarket.dev host (`aicom-funnel.timer`, 07:25 UTC)
  and writes `/var/www/aicom-referrers/funnel.json`: page views by entry channel and area, and the steps at each
  seller (price asked, shown, failed, handoff), for browsers that loaded a page script or sent a page event that
  day. Fetchers with a browser's user agent that loaded no script are one number, `noScriptViews`; visits that drew ten or
  more different pages in the day (crawlers that run scripts, test runs) are another, `sweepViews`.
- nginx serves it at `/.aicom/funnel.json` to the collector's host only, from the same host-local snippet.
- `collect.py` reads it (`SIGNALS_FUNNEL_URL` in the unit) into section 4 of the facts. It is never news; the agent
  sends it as its own short message every day. A summary more than two days old is named among the sources that
  did not answer.
- `install_funnel.sh <ssh arguments…>` installs the host side.

Limits: a browser sends only the site's origin for most cross-site visits, so the page is often just `https://site/`;
a site already seen is not reported again when another of its pages links to us; a visit whose Referer is withheld
(`noreferrer`, apps, mail) is invisible.

Titles and comment excerpts in the facts are other people's text. The collector flattens them to one plain line and
the agent's prompt treats them as data; the agents also run under the WARDEN flow guard.
