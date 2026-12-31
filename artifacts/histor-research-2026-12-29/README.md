# HISTOR Research & Adoption · 29 December 2026

At 19:31 UTC histor-new began serving [five languages](https://histor.modelmarket.dev/datasets/research/ru.html#reuse) and [two more entries in the bibliography](https://histor.modelmarket.dev/datasets/cite/#works) from local main commit `c3f399063`. The two SCITT comments are reports by participants. The bibliography lists the ASGP data report and RugSnare release checks. Evidence and limits are in [the source notes](../../histor/docs/research/README.md).

## Release record

- Compared the seven current files on the server against a clean build of the preceding revision. All bytes matched. The active nginx site and citation generator also matched main before the change. The old bibliography included the exact previous works block.
- Built from a Git archive of `c3f399063`. The static release lives in `/var/www/histor/pages-c3f399063` behind `/var/www/histor/research-pages`. Only the nested alias in the HISTOR server block changed. The previous dataset directory remains intact. Both key material and the signed note have identical hashes at their original URLs.
- Installed the matching daily generator at `/usr/local/lib/histor-cite-index.py`. Replaced the previous works block in the existing citation HTML, preserving the 13 snapshot rows and the entire BibTeX file. The daily timer remains enabled on its existing schedule.
- Rollback copies are in `/root/histor-pages-c3f399063/before/`. If necessary, restore the saved HISTOR site file, generator and citation HTML to their original paths, check nginx configuration and reload nginx. The previous site file serves the original seven files directly. The HISTOR application, log and database needed no changes.

## Checks

- Eleven offline tests covered generated evidence and dataset indexes. The wider run with checkpoint and landing tests passed 55 tests including these eleven. Eight PostgreSQL variants were skipped without HISTOR_TEST_DATABASE_URL. Ruff passed.
- Chromium checked five local translations at widths 320, 390, 768, 900, 1081 and 1440. Fonts loaded, navigation reached the new section and no horizontal overflow appeared. Preview screenshots show the [research papers](top.png), [desktop section](reuse-1440.png) and [mobile section](reuse-390.png).
- The nginx configuration test passed before reload. On the host the release matched over HTTPS. The [public check](public.json) records ten public responses matching expected hashes, including the English directory URL and index file. Existing CORS and one-hour cache headers were preserved.
