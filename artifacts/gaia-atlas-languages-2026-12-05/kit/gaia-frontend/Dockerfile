# GAIA landing (iot.modelmarket.dev), 2026-12-05: the five ecosystem languages (en/ru/es/fr/zh) with a switcher,
# English by default. FROM the image gaia-gaia-frontend-1 runs; the built page replaces index.html and assets/.
ARG BASE
FROM ${BASE}
RUN rm -rf /usr/share/nginx/html/assets /usr/share/nginx/html/index.html
COPY files/dist/ /usr/share/nginx/html/
LABEL org.opencontainers.image.title="gaia frontend languages 2026-12-05"
