# ATLAS, 2026-12-05, third step: the header note had no style and the side panels sat at a fixed 72px, so the note ran
# over the Layers panel (owner: «текст на меню наезжает»). Small muted note, panels placed by the measured header
# height, header stacked on narrow screens. Same files into the served copy (atlas/_static) and frontend/public.
ARG BASE
FROM ${BASE}
COPY files/assets/atlas.js files/assets/atlas.css /app/atlas/_static/assets/
COPY files/index.html files/embed.html /app/atlas/_static/
COPY files/assets/atlas.js files/assets/atlas.css /app/frontend/public/assets/
COPY files/index.html files/embed.html /app/frontend/public/
LABEL org.opencontainers.image.title="atlas header no longer covers the panels 2026-12-05"
