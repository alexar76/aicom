# GAIA 0.6.0 (2026-12-06): EV chargers over OCPP 1.6J, the per-device plausibility profile, a real-time clock for
# real actuators. FROM the running image (GAIA 0.5.0).
ARG BASE
FROM ${BASE}
COPY files/__init__.py files/actuation.py files/app.py files/plausibility.py files/capabilities.py files/ocpp.py /app/gaia/gaia/
COPY files/devices/ocpp_charger.py /app/gaia/gaia/devices/ocpp_charger.py
RUN python -c "import gaia, websockets; assert gaia.__version__=='0.6.0'; from gaia.ocpp import OcppCentral; from gaia.devices.ocpp_charger import OcppCharger; from gaia.actuation import KINDS; assert 'ocpp16' in KINDS"
