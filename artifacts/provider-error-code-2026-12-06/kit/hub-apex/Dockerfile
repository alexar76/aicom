# Hub, 2026-12-06: a buyer sees the provider's stable error code ("Provider returned 402 (allowance_required)"),
# never its text. provider_errors.py is new; the two invoke parts are this hub's running files plus the two-line change.
ARG BASE
FROM ${BASE}
COPY files/provider_errors.py /app/aimarket_hub/provider_errors.py
COPY files/local_delivery.py /app/aimarket_hub/hub_routes/invoke_parts/local_delivery.py
COPY files/federated_delivery.py /app/aimarket_hub/hub_routes/invoke_parts/federated_delivery.py
LABEL org.opencontainers.image.title="modelmarket-hub provider error code 2026-12-06"
