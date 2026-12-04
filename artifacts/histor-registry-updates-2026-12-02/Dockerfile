# FROM the image histor-histor-1 runs (0d1137d3, the security overlay of aicom main f80d7ee4a): crawler.py and
# store.py of aicom main b05800a47 — the hourly declaration read also applies registry entries the mirror stored
# since its last look to targets already listed (new version, declared sets, signed statement).
ARG BASE
FROM ${BASE}
COPY overlay/histor/crawler.py overlay/histor/store.py /app/histor/
LABEL org.opencontainers.image.revision=b05800a47
