# ATLAS: pages and the site icon out of /openapi.json · 23 December 2026 UTC

One file, `atlas/main.py`: `/`, `/embed` and `/favicon.svg` have `include_in_schema=False`. A directory of APIs had listed
"Favicon.svg API" among ours. All three are served as before. Version stays 0.5.4 (not on PyPI yet).

Rolled as one `COPY` layer on the running image (`atlas-054-queries-20261221:pack`, whose `main.py` equals main's previous
one, `cf3073a5…`), with `rollout_container.py` from the hub kit.

Live 20:26 UTC: the pages and the icon answer 200, `/openapi.json` has 43 paths and none of the three. The previous container
is kept as `atlas-atlas-1-security-prev-1798057548123616643`.
