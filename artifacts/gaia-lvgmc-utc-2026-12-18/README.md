# GAIA: Latvian LVGMC timestamps read as UTC (2026-12-18)

Owner request: «Fix GAIA», after the outside-signals pass of 2026-12-18.

## Why
A research issue outside our repositories (RivRetrieve/RivRetrieve#1320, comment of 2026-12-18 08:05 UTC) noted that
`alexar76/gaia` reads `hidro_operativie_dati.csv` as UTC+3 (Europe/Riga), while LVGMC documents UTC. Checked the same
evening: at 19:28 UTC the newest row of `meteo_operativie_dati.csv` was 19:00 and of `hidro_operativie_dati.csv` 18:00,
so the file is UTC. With the fixed +3 h each Latvian reading looked 3 h older, and the 6 h freshness window was in
effect 3 h. Nothing was posted in that issue.

## Change
Main f9bca553a: `gaia/gaia/devices/live_p12.py` and `live_p12_lv.py` read naive LVGMC `DATETIME` as UTC; tests build
LVGMC times in UTC; new `test_lvgmc_datetime_is_utc` (4 h old = fresh, 7 h old = offline). 94 P12 tests pass on
Python 3.11 (`uv run --python 3.11 --frozen --extra dev`).

## Rollout on attested, 19:47:23 UTC
- Before: container ran `gaia-handoff-water3-20261216:fa55adf14cd9`; both files in it hashed equal to main before
  this commit (41d04823…, 17f02f19…), so the roll changes only these two files.
- Image `gaia-lvgmc-utc-20261218:f9bca553a` = `FROM gaia-handoff-water3-20261216:fa55adf14cd9` + `COPY payload/ /app/`
  (build dir `/root/gaia-lvgmc-utc-20261218`); files in the image hash 8ef93091… and 13f0ef4c…, equal to main.
- Compose tag line in `/root/aicom/gaia/docker-compose.om-selfhost.yml`; backup `….pre-lvgmc-utc-20261218`.
- After 2.5 min: health ok, 1,155 devices (same as before), no errors in the log; all 14 Latvian stations read
  (14 before the roll too: the source was about an hour behind, inside both windows).

## Rollback
`cp -p docker-compose.om-selfhost.yml.pre-lvgmc-utc-20261218 docker-compose.om-selfhost.yml`, then
`docker compose -f docker-compose.yml -f docker-compose.om-node.yml -f docker-compose.om-selfhost.yml --env-file .env.gaia up -d --no-deps gaia-backend`.
