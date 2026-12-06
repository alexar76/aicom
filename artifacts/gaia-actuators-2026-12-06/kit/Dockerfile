# GAIA 0.5.0 (2026-12-06): Tasmota multi-relay channels, Shelly Gen2+ PM over MQTT RPC, Home Assistant switches,
# FROM the running image (do-pack 0.4.1). Docs and the owner's agent are not in the image.
ARG BASE
FROM ${BASE}
COPY files/__init__.py /app/gaia/gaia/__init__.py
COPY files/actuation.py /app/gaia/gaia/actuation.py
COPY files/app.py /app/gaia/gaia/app.py
COPY files/devices/plug.py /app/gaia/gaia/devices/plug.py
COPY files/devices/homeassistant.py /app/gaia/gaia/devices/homeassistant.py
RUN python -c "import gaia; assert gaia.__version__=='0.5.0'; from gaia.devices.homeassistant import HomeAssistantPlug; from gaia.devices.plug import ShellyPlug; from gaia.actuation import KINDS; assert 'shelly-mqtt' in KINDS"
