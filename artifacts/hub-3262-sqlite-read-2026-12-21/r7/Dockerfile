# Hub 3.26.2 overlay (2026-12-21): a read no longer leaves a statement open on the shared SQLite connection
# (db_backend.py) and the version (__init__.py). FROM the running 3.26.1 image; one COPY layer, no RUN.
ARG BASE
FROM ${BASE}
COPY tree/ /
