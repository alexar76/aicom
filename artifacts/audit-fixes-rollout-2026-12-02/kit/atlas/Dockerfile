# ATLAS, security audit 2026-12-02 (aicom main f613aa810): only an anonymous GET/HEAD under /api/ is marked public,
# with Vary by the token headers; every other /api/ answer is private, no-store.
ARG BASE
FROM ${BASE}
COPY files/atlas/main.py /app/atlas/main.py
LABEL org.opencontainers.image.revision=f613aa810
