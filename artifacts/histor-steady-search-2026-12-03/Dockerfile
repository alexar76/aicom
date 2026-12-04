# FROM the image histor-histor-1 runs (18e89b8b): store.py + app.py — /api/v1/servers?sort=steady&fields=all, for
# modelmarket.dev's find_server (aicom main 08b5cfd24).
ARG BASE
FROM ${BASE}
COPY overlay/histor/store.py overlay/histor/app.py /app/histor/
LABEL org.opencontainers.image.revision=08b5cfd24
