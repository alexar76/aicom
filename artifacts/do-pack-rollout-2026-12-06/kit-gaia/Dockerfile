# GAIA Do-pack 0.4.1 (2026-12-06): SYKE / Autobahn / Trafikverket / ČHMÚ air.
ARG BASE
FROM ${BASE}
COPY files/__init__.py /app/gaia/gaia/__init__.py
COPY files/app.py /app/gaia/gaia/app.py
COPY files/capabilities.py /app/gaia/gaia/capabilities.py
COPY files/source_policy.py /app/gaia/gaia/source_policy.py
COPY files/devices/live.py /app/gaia/gaia/devices/live.py
COPY files/devices/_policy.py /app/gaia/gaia/devices/_policy.py
COPY files/devices/live_syke.py /app/gaia/gaia/devices/live_syke.py
COPY files/devices/live_autobahn.py /app/gaia/gaia/devices/live_autobahn.py
COPY files/devices/live_trafikverket.py /app/gaia/gaia/devices/live_trafikverket.py
COPY files/devices/live_chmi_air.py /app/gaia/gaia/devices/live_chmi_air.py
RUN python -c "import gaia; assert gaia.__version__=='0.4.1'; from gaia.devices import live_syke, live_autobahn, live_trafikverket, live_chmi_air"
