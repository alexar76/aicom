# Apex hub, 2026-12-03 (aicom main 4df1ea992): the safety gate reads a company's number in a public register as an
# identifier, not an SSN, and reads an input the way it reads an answer. One file; the hub loads it from /app.
ARG BASE
FROM ${BASE}
COPY files/safety_gate.py /app/aimarket_hub/safety_gate.py
LABEL org.opencontainers.image.revision=4df1ea992
