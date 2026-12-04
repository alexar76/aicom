# FROM the image histor-histor-1 runs (b08463a1, steady-search-20261203): MTL/1.3 — observation and continuity labels
# carry the extras digest (toolSet.extras); a continuity label at the read where an annotation moved alone.
ARG BASE
FROM ${BASE}
COPY overlay/histor/labels.py overlay/histor/crawler.py overlay/histor/dataset.py /app/histor/
LABEL org.opencontainers.image.title="histor label extras (MTL/1.3) 2026-12-04"
