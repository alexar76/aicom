# FROM the image histor-histor-1 runs (11796f9f): check.py and revision_monitor.py of aicom main 03a82b9eb — /check
# reports a tool list no revision signs to the caller and signs no security event for it.
ARG BASE
FROM ${BASE}
COPY overlay/histor/check.py overlay/histor/revision_monitor.py /app/histor/
LABEL org.opencontainers.image.revision=03a82b9eb
