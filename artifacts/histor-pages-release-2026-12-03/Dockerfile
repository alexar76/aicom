# FROM the image histor-histor-1 runs (ab98c76e): the whole histor package and landing folder of aicom main, and
# bleach, which main's app.py has needed since 2026-11-30 (the hardening of the prerendered HTML). Brings production to
# main: seven files there were older, and this adds the pages of 2026-12-03 (/declared, /p/<publisher>, /weekly).
ARG BASE
FROM ${BASE}
USER 0
RUN /opt/venv/bin/pip install --no-cache-dir "bleach>=6.2,<7" && /opt/venv/bin/python -c "import bleach; print('bleach', bleach.__version__)"
COPY overlay/histor/ /app/histor/
COPY overlay/docs/landing/ /app/docs/landing/
USER 65532:65532
LABEL org.opencontainers.image.revision=8361b2f78
