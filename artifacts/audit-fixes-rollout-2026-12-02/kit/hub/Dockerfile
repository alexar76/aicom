# Hub, security audit 2026-12-02 (aicom main f613aa810): AIMARKET_SANDBOX_STUB_INVOKE is refused in production where
# it is read (sandbox_trials.py). local_delivery.py is left alone here: on this hub it is not the main version.
ARG BASE
FROM ${BASE}
COPY files/sandbox_trials.py /app/aimarket_hub/sandbox_trials.py
LABEL org.opencontainers.image.revision=f613aa810
