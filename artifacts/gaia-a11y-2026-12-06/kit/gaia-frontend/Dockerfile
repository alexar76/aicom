# GAIA landing (iot.modelmarket.dev), 2026-12-06 (owner «Да, исправь всё»): links for people (ATLAS, capabilities,
# source, hub), a text description of the 3D scene, a pause button that also starts paused under
# prefers-reduced-motion, language buttons at least 28px high. FROM the image gaia-gaia-frontend-1 runs; the built
# page replaces index.html and assets/.
ARG BASE
FROM ${BASE}
RUN rm -rf /usr/share/nginx/html/assets /usr/share/nginx/html/index.html
COPY files/dist/ /usr/share/nginx/html/
LABEL org.opencontainers.image.title="gaia frontend accessibility 2026-12-06"
