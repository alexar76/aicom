# Apex hub, security audit 2026-12-02 (aicom main f613aa810): AIMARKET_SANDBOX_STUB_INVOKE is refused in production
# where it is read, and a factory error is answered by the stub only for an unpaid sandbox trial.
ARG BASE
FROM ${BASE}
COPY files/sandbox_trials.py /app/aimarket_hub/sandbox_trials.py
COPY files/local_delivery.py /app/aimarket_hub/hub_routes/invoke_parts/local_delivery.py
LABEL org.opencontainers.image.revision=f613aa810
