## 0.4.1 — 2026-12-05

Five live physical sources on existing SKUs (fail-closed when keyed feeds are unset):

- **SYKE Finland hydrology** (`gaia.river.read@v1`, `syke-*-01`) — daily provisional discharge from Hydrologiarajapinta 1.2; CC BY 4.0.
- **German Autobahn warnings** (`gaia.road.events.read@v1`, `autobahn-road-warnings-01`) — BASt `verkehr.autobahn.de` notices with published geometry.
- **Trafikverket road weather** (`gaia.road.read@v1`, `trafikverket-road-01`) — Swedish roadside WeatherMeasurepoint cluster; needs `GAIA_TRAFIKVERKET_API_KEY`; CC0.
- **ČHMÚ Czech PM2.5** (`gaia.air.read@v1`, `cz-aq-*-01`) — hourly operational PM2.5 from `opendata.chmi.cz`; distinct from `cz-wx-*` weather pins.

No new map layers: devices reuse `river`, `road_events`, `road`, and `air`.
