# FROM the image histor-histor-1 runs (5bb6a289, sync-targets-batches-20261203, started 2026-12-03 10:17 UTC): service.py and crawler.py of aicom
# 795327f8b — the registry mirror applies the entries it stored to listed targets right after the sync.
ARG BASE
FROM ${BASE}
COPY overlay/histor/service.py overlay/histor/crawler.py /app/histor/
LABEL org.opencontainers.image.revision=795327f8b
