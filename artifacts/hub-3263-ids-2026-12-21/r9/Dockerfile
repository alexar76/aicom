# Hub 3.26.4 overlay (2026-12-21): a read filtering on a word like 'grant' hands its PostgreSQL connection back
# (db_backend.is_read_only_sql ignores string literals). FROM the running 3.26.3 image; one COPY layer, no RUN.
ARG BASE
FROM ${BASE}
COPY tree/ /
