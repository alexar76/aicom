# Hubs other than the apex (canary, hunt, uni, attested), 2026-12-04: the compact manifest form (spec §7.3.2.1) — a bare base64 string over the whole manifest,
# under the advertised key — is accepted by the assay and the crawler (Machina, mach402.dev, pending since 2026-10-19).
# federation_assay.py is the running file plus this change (the running file differs from main only in a default
# judge-model string that the env overrides).
ARG BASE
FROM ${BASE}
COPY files/signing.py /app/aimarket_hub/signing.py
COPY files/federation_assay.py /app/aimarket_hub/federation_assay.py
COPY files/validator.py /app/aimarket_hub/validator.py
COPY files/manifest.json /app/aimarket-protocol/schemas/manifest.json
LABEL org.opencontainers.image.title="modelmarket-hub compact manifest signature 2026-12-04"
