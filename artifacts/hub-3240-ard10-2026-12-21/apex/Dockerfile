# Apex variant (2026-12-21): the apex image has 425 layers, and a RUN step on it fails ("mount options is too long").
# One COPY layer and no RUN; build.sh checks every new file and runs smoke.py in the image instead.
ARG BASE
FROM ${BASE}
COPY tree/ /
