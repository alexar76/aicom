# GAIA, security audit 2026-12-02 (aicom main 03a82b9eb): production is any true AIFACTORY_PROD, GAIA_VERIFY_AUTH=0
# does not open /v1/verify in it, and a feeder device may have a token of its own (GAIA_FEEDER_TOKEN__<DEVICE>).
ARG BASE
FROM ${BASE}
COPY files/gaia/app.py /app/gaia/gaia/app.py
COPY files/gaia/devices/feeder.py /app/gaia/gaia/devices/feeder.py
LABEL org.opencontainers.image.revision=03a82b9eb
