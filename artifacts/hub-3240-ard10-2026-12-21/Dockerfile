# Hub 3.24.0 overlay (2026-12-21): ARD 1.0 (main f0a120e1a), on top of the 3.23.3 images (hub-poolleak-20261221).
# FROM the running hub image; each file replaced equalled main before these changes (expect-*.txt, checked by build.sh).
ARG BASE
FROM ${BASE}
COPY files/ard.py /app/aimarket_hub/ard.py
COPY files/hub_routes_ard.py /app/aimarket_hub/hub_routes/ard.py
COPY files/ai_catalog.py /app/aimarket_hub/ai_catalog.py
COPY files/api.py /app/aimarket_hub/api.py
COPY files/static_ai-catalog_profiles_did-web-eddsa-v1.md /app/aimarket_hub/static/ai-catalog/profiles/did-web-eddsa-v1.md
COPY files/__init__.py /app/aimarket_hub/__init__.py
RUN python3 -c "import aimarket_hub; assert aimarket_hub.__version__ == '3.24.0', aimarket_hub.__version__"
