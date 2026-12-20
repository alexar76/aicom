# modelmarket-hub (apex, 2026-12-20): llms.txt names check_carrier. FROM the running hub image (nb-carrier-20261220).
ARG BASE
FROM ${BASE}
COPY files/llms.txt /app/aimarket_hub/static/llms.txt
RUN grep -q "check_carrier" /app/aimarket_hub/static/llms.txt
