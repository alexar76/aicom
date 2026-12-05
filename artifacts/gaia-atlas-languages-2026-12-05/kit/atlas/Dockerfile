# ATLAS (atlas.modelmarket.dev), 2026-12-05: a language switcher for its five languages, English by default (not the
# browser's). FROM the image atlas-atlas-1 runs; five frontend files are main's (they also carry main's newer shell
# note and canonical/OG tags, which this host had not received).
ARG BASE
FROM ${BASE}
COPY files/assets/i18n.js files/assets/atlas.js files/assets/themes.css /app/frontend/public/assets/
COPY files/index.html files/embed.html /app/frontend/public/
LABEL org.opencontainers.image.title="atlas languages switcher 2026-12-05"
