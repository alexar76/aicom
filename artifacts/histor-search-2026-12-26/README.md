# HISTOR server pages for search

Source `da7ce106e62f700023bfeae5eb210cd2b0fc0a7c` shortens server and package titles in five languages, puts the latest recorded change in the initial HTML, and links to exact tool changes. Exact-event URLs retain the server's canonical URL for the selected language. Missing server pages return 404. There are no new indexable routes or database migrations.

Focused tests passed 29 cases on SQLite. The broader six-file SQLite/CSP/i18n check and a Chromium run passed. The focused run skipped 25 Postgres cases without a test DSN. There is no new Search Console result for traffic or indexing.

The candidate was built from the exact running HISTOR v2 image. All three live source files matched the preceding `main`; the three files in the candidate matched `da7ce106e`. The baked WARDEN package did not change. Candidate `histor-log-v2:server-search-da7ce106e`, image `sha256:08e474f1f52f9d0d8c18448a5117ba7c9468c2cd47436d81d57dabf7cc23e2cc`, is staged on histor-new and admin-vps. The rollback-capable switch is in `/root/histor-search-20261226.3opBXl/roll.sh` on histor-new.

Switch returned 75 before replacing a container. At 18:49 UTC HISTOR was still processing crawl `81095`, started at 16:44 UTC. The previous days' crawls finished around 02:00 UTC. Wait for the crawl and the witness or backup window to clear, and recheck that the three files still match `main` and the current base image before retrying. The script checks health, the exact Formguide change, a localized canonical, 404, and log continuity. Then verify the existing scanner binding using the same build and check the public page before reporting a rollout or submitting its canonical URL to IndexNow.

## Rolled out on 27 December

The three files went live at 08:24:55 UTC on 27 December as part of `histor-log-v2:main-07bed752c`, together with three other files that were in `main` and not running. The candidate above was not used. See `artifacts/fleet-to-main-2026-12-27/README.md`.
