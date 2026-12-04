# Factory, security audit 2026-12-02 (aicom main f613aa810): the production guard blocks a start on an admin file it
# could not read or a password check that raised; the support chat has one hourly ceiling for all callers.
# support_chat.py is the running version (main 0e29b8fe1 of 2026-10-08) plus the 22 lines of the ceiling, not the
# main file: the running factory does not have the modules main's version imports.
ARG BASE
FROM ${BASE}
COPY files/prod_startup_guard.py /app/security/prod_startup_guard.py
COPY files/support_chat.py /app/web/backend/api/support_chat.py
LABEL org.opencontainers.image.revision=f613aa810
