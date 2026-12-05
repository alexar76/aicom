# ATLAS, 2026-12-05 (owner «Да, исправь»): language buttons at least 28px high (WCAG 2.5.8 target 24px), the Layers
# panel leaves room for the Analyst button on phones, theme names translated. Same six files into the served copy
# (atlas/_static) and frontend/public.
ARG BASE
FROM ${BASE}
COPY files/assets/atlas.css files/assets/i18n.js files/assets/theme.js files/assets/themes.css /app/atlas/_static/assets/
COPY files/index.html files/embed.html /app/atlas/_static/
COPY files/assets/atlas.css files/assets/i18n.js files/assets/theme.js files/assets/themes.css /app/frontend/public/assets/
COPY files/index.html files/embed.html /app/frontend/public/
LABEL org.opencontainers.image.title="atlas accessibility fixes 2026-12-05"
