# ATLAS, 2026-12-05, second step: the app serves atlas/_static first (the packaged copy of frontend/public), so the
# same five files go there too. FROM languages-20261205:atlas-atlas-1 (which updated /app/frontend/public only).
ARG BASE
FROM ${BASE}
COPY files/assets/i18n.js files/assets/atlas.js files/assets/themes.css /app/atlas/_static/assets/
COPY files/index.html files/embed.html /app/atlas/_static/
LABEL org.opencontainers.image.title="atlas languages switcher 2026-12-05 (served copy)"
