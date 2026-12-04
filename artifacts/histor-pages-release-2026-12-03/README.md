# HISTOR: production brought to main, with the pages of 2026-12-03 — rollout

Owner, 2026-12-03, on a list of automatic visibility steps: yes to a page of publishers with a verified declaration,
a README badge from `histor declare`, a weekly page of numbers with a feed, and pages for search.

What production gets (aicom main 8361b2f78): `/declared` and `/api/v1/declared`; `/p/<namespace>`;
`/weekly/<year>-W<week>`, `/weekly`, `/weekly/feed.xml`, `/api/v1/weekly/…`; `sitemap-publishers.xml` and the new
pages in `sitemap-site.xml`; schema.org data and a publisher link on every server page. And everything main had that
production did not: seven files were older (`app.py`, `digest_xcheck.py`, `watch_paid.py`, `peers.py`, `__init__.py`,
`__main__.py`, no `declare_cli.py`), among them the allowlist sanitiser for prerendered HTML of 2026-11-30, which needs
`bleach`. Another session's rollout of 2026-12-02 could not reach this host, so those changes had never gone out.

Image: FROM the running ab98c76e, `pip install "bleach>=6.2,<7"` (6.4.0), then the whole `histor/` package and
`docs/landing/` of main. Before building, `switch.sh` compared every file of the running container with the overlay:
the eleven that differed were exactly the expected ones. Tests in the new image, mounted as `/app/tests`:
1,497 passed, 372 skipped, 3 deselected. Left out by name, because they read files the serving image does not carry
(`sandbox/`, `scripts/`, `test-vectors/`, `examples/`, `deploy/`): eleven modules and two tests; and the stdio test
that fails under load with old and new code alike. In the repository the full suite on SQLite and PostgreSQL 18:
2,168 passed, 9 skipped. The kit's copies of `tests/` and of the overlay are not kept here: they are
`histor/tests`, `histor/histor/*.py` and `histor/docs/landing/` of 8361b2f78 (`overlay.sha256` lists the 126 files).

Switched 13:22:53 UTC, image 1ad6ceb3, tag `histor-histor:pages-release-20261203` (`switch.log`): 28 routes 200,
two wrong addresses 404, `/check` signed with `target.toolCount`, `bleach` importable, batched listing and
`inspect_index` in place. `/weekly/2026-W48` took 6.7 s on its first request (the week is counted once, then kept in
`meta` under `weekly.numbers/1:2026-W48`); the same week as JSON right after took 0.13 s.

Checked after, from outside and in a browser: all 126 files of `histor/*.py` and `docs/landing/` in the container
equal main; `/declared`, `/weekly/2026-W48` and `/p/ai.homouniversalis` keep their server-rendered text after
`desk.js` has run (it rewrites the navigation, so it did run); the server page has its JSON-LD with the breadcrumb.
Live numbers at the switch: 20 servers of 3 publishers with a signed statement that verifies (ai.homouniversalis 15,
com.rtlpdf 1, dev.modelmarket 4 — the last are the operator's own, marked by the next rollout,
`../histor-declared-own-mark-2026-12-03/`), all 20 agreeing with the reading; no unsigned declaration in force;
week 2026-W48: 48,743 changes at 7,486 servers, 5,079 of them with no version moving; 3,303 publisher pages in the
sitemap.

Measured on the production database before writing the queries: a week of `security_events` takes 9.4 s to count,
so that number is not on the page; a publisher's rows are one pass of `targets` (0.8 s), cached five minutes.

Not done here: the pages are English only; IndexNow submits server pages, not these; DIOSCURI's relay of the weekly
feed to Bluesky is in main (`KERYX_NUMBERS_FEED_URL`) and not deployed on admin-vps; `histor declare`'s badge line
reaches publishers with the next PyPI release of aimarket-histor.

Rollback: `/root/histor-pages-release-20261203/switch.sh rollback` (back to ab98c76e; the kept week numbers stay in
`meta` and an older image ignores them). `/opt/histor/histor/*.py` as they were are in `opt-prev/` there.
