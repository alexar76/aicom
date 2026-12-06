# GAIA 0.6.0: EV chargers over OCPP 1.6J — 2026-12-06

Owner: «Да, начинай OCPP» (item 5 of the assessment in `artifacts/gaia-actuators-2026-12-06`).

## What it is

GAIA as the central system of the owner's charger (`kind: ocpp16`): `gaia/ocpp.py` (sessions, the charger's calls,
GAIA's calls bridged from the controller's threads to the socket loop), `gaia/devices/ocpp_charger.py` (on =
RemoteStartTransaction with a TxProfile that drops to 0 A at the paid end, the charger's own hard stop; off =
RemoteStopTransaction; meter = TriggerMessage(MeterValues) or the 10 s reports GAIA configures after boot),
`/ocpp/{cp_id}` WebSocket in `gaia/app.py` (subprotocol ocpp1.6, HTTP Basic against the password's SHA-256 in the
file; refused for anyone else, and for everyone when no charger is listed). Plausibility profile `ocpp_evse`
(43.5 kW; the energy register is checked against the device's own maximum). Docs: `docs/ACTUATION.md` + ru/es/fr/zh.

Found on the way: a real actuator on a GAIA without live relays would stamp frozen simulation time; the clock is now
real-time whenever the actuators file lists a real device (`real_actuators_listed`).

## Tests

- `tests/test_ocpp.py` (34): meter parsing, a simulated charge point on its own loop through the controller (start
  with the profile, verified; off verified; a full car refused and switched back off; no power reports; no
  TriggerMessage; disconnected), tags (GAIA's and the owner's cards only), boot configuration, unknown calls, Basic
  auth, the WebSocket handshake (wrong subprotocol, no password, accepted, boot answered, ChangeConfiguration sent),
  the operator's file (bad entries, shared connector, different passwords), the clock switch, a session learned
  from meter reports after a restart. Whole GAIA: 1077 passed (gVisor, Python 3.12).
- `e2e_simulator.py`, output in `e2e-run.txt`: a real GAIA (uvicorn), a charge point over a real WebSocket
  (`websockets`), the owner's command over HTTP signed with a fresh wallet. on for 30 min → RemoteStartTransaction
  with a 0 A step at 1800 s, verified at 3680 W; off → RemoteStopTransaction, verified at 0 W. The first run failed
  on `consistency:energy` because the simulator added 10 Wh in under a second; the plausibility check was right and
  the simulator now integrates power over real time.

No physical charger has been connected.

## Rollout (attested)

`kit/` FROM the running image (0.5.0): seven files into `/app/gaia/gaia/` (two new); `build.sh` checked the five
running files equal main before the change. Production's actuators file: `plug-sim-01` only, so no central system
is built and `/ocpp/` refuses every connection; nginx sends `/ocpp/` to the landing (not to GAIA) until an operator
adds a charger and the documented `location /ocpp/` block. Open alerts before: none.
`ROLLOUT_HEALTH_TIMEOUT=480 rollout_container.py gaia-gaia-backend-1 --image gaia-ocpp-0.6.0-20261206:gaia-gaia-backend-1
--health http://127.0.0.1:9320/health`: healthy; previous container `gaia-gaia-backend-1-security-prev-1796575670911000934`.
Compose pin line 19 of `/root/aicom/gaia/docker-compose.om-selfhost.yml` (before: `/root/gaia-ocpp-20261206/
docker-compose.om-selfhost.yml.before`); valid with the project's three compose files. Live: `/health` 0.6.0, 1155
devices; actuator list unchanged; no errors in the log.

## Rollback

`cd /root/gaia-ocpp-20261206 && ROLLOUT_HEALTH_TIMEOUT=480 python3 rollout_container.py gaia-gaia-backend-1 --image
gaia-actuators-0.5.0-20261206:gaia-gaia-backend-1 --health http://127.0.0.1:9320/health`, then restore the compose file.
