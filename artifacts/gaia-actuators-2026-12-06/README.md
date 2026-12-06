# GAIA 0.5.0: more device kinds and an owner's agent — 2026-12-06

Owner: «что ещё можем приделать к управлению» → «Давай, начни с Tasmota и Shelly», then «оцени на полезность,
реализуемость и делай по очереди всё».

## Assessment (the order it was done in)

GAIA charges for a command only when the effect is measured within a short window, so a device must meter its own load.

| # | Item | Usefulness | Feasibility | Done |
|---|---|---|---|---|
| 1 | Tasmota multi-relay channels | high, cheap devices | small | yes |
| 2 | Shelly Gen2+ PM | high, widest installed base | small driver | yes |
| 3 | Home Assistant switch + power sensor | high, reaches Zigbee/Z-Wave/Matter/clouds | medium; tested on a fake API | yes |
| 4 | Owner's agent: cheapest window, PM2.5 | high as an example | owner side, existing capabilities | yes; rain rule not possible (no precipitation reading) |
| 5 | EV charger over OCPP | high | large: GAIA would host an OCPP central system; only a simulator to test with | next, separately |
| 6 | Thermostats/AC by setpoint | medium | low: the effect takes minutes | no; documented why; power switching via a metering plug works |

## Code (main a78a03d3c, ea1fd930d)

`gaia/devices/plug.py` (Tasmota `channel`, `ShellyPlug`), `gaia/devices/homeassistant.py`, `gaia/actuation.py`
(kinds, `channel`, Home Assistant fields hidden from the public list), `gaia/app.py`, `scripts/owner_agent.py`,
`config/owner-agent.example.yaml`, `config/actuators.example.yaml`, `docs/ACTUATION.md` + ru/es/fr/zh, CHANGELOG,
version 0.5.0. Tests in gVisor on competing-lab (Python 3.12): GAIA 1043 passed, 7 skipped. One race found and fixed
by a test: a Shelly reply arriving on the broker thread before the request id was recorded.

## Rollout (attested)

`kit/` FROM the running image (do-pack 0.4.1): five files into `/app/gaia/gaia/`; `build.sh` checked the four running
files equal main before the change and `homeassistant.py` absent. Production's actuator file loads in the new image
(`plug-sim-01`, sim-plug, public — the only actuator). Open alerts before: none (pingblip disk had just cleared).
`ROLLOUT_HEALTH_TIMEOUT=480 rollout_container.py gaia-gaia-backend-1 --image gaia-actuators-0.5.0-20261206:gaia-gaia-backend-1
--health http://127.0.0.1:9320/health`: healthy; previous container `gaia-gaia-backend-1-security-prev-1796572704769783921`.
Compose pin `/root/aicom/gaia/docker-compose.om-selfhost.yml` line 19 → the new image (before:
`/root/gaia-actuators-20261206/docker-compose.om-selfhost.yml.before`); valid with all three compose files
(`docker-compose.yml`, `.om-node.yml`, `.om-selfhost.yml` — the project's own set; two of them alone fail on
`open-meteo`, as before).

Live: `/health` 0.5.0, 1155 devices; `gaia.actuator.list@v1` lists plug-sim-01 as before; no errors in the log.

## Rollback

`cd /root/gaia-actuators-20261206 && ROLLOUT_HEALTH_TIMEOUT=480 python3 rollout_container.py gaia-gaia-backend-1 --image
aicom-security:gaia-dopack-0.4.1-20261206 --health http://127.0.0.1:9320/health`, then restore the compose file.
