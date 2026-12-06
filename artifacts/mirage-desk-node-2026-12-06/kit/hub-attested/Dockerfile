# Hub attested, 2026-12-06: a knock from a service that is not a hub (mirage.fyi) now learns what to do.
# - federation_assay.py: the running file plus `fetch_failed_detail` (the "fetch failed" text names the URL the hub
#   asked for, not the pinned IP, and drops httpx's MDN line);
# - terminal-home.html, hub-ui-i18n.json: this hub's running files plus the "Not a hub? `aimarket node` …" line in the unapproved-hub card
#   (each hub serves its own branded copy).
ARG BASE
FROM ${BASE}
COPY files/federation_assay.py /app/aimarket_hub/federation_assay.py
COPY files/terminal-home.html /app/terminal-home.html
COPY files/hub-ui-i18n.json /app/hub-ui-i18n.json
LABEL org.opencontainers.image.title="modelmarket-hub not-a-hub hint 2026-12-06"
