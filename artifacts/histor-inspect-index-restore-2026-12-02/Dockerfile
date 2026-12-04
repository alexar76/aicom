# FROM the image histor-histor-1 runs (676a8f70): revision_monitor.py of aicom main 3011dedc1 — inspect_index is back
# (the /check fix had removed it; RevisionIngest.sync_one calls it).
ARG BASE
FROM ${BASE}
COPY overlay/histor/revision_monitor.py /app/histor/
LABEL org.opencontainers.image.revision=3011dedc1
