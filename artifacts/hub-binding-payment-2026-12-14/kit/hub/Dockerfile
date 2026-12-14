# Hub 3.23.0 overlay, 2026-12-14: a call paid over x402 gets a version 2 receipt binding that names the payment
# (spec §7.3.9). FROM the running 3.22.9 image (its files equal main); seven files change, no migration.
ARG BASE
FROM ${BASE}
COPY files/receipt_binding.py /app/aimarket_hub/receipt_binding.py
COPY files/hub_routes_invoke.py /app/aimarket_hub/hub_routes/invoke.py
COPY files/hub_routes_invoke_parts_local_admission.py /app/aimarket_hub/hub_routes/invoke_parts/local_admission.py
COPY files/hub_routes_invoke_parts_federated_admission.py /app/aimarket_hub/hub_routes/invoke_parts/federated_admission.py
COPY files/api_models.py /app/aimarket_hub/api_models.py
COPY files/hub_routes_verification.py /app/aimarket_hub/hub_routes/verification.py
COPY files/__init__.py /app/aimarket_hub/__init__.py
LABEL org.opencontainers.image.title="modelmarket-hub 3.23.0 binding payment 2026-12-14"
