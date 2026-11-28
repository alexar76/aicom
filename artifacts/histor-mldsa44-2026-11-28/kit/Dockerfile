# FROM the image HISTOR's tag `latest` points to (the running application's image plus the peer-check modules of
# 2026-11-27); four files of aicom ac7bd6976: ML-DSA-44 verifier keys and checkpoint cosignatures, several keys per
# witness in witness-submit, one stored line per key of a witness.
ARG BASE
FROM ${BASE}
COPY overlay/histor/checkpoint.py overlay/histor/cosign_cli.py overlay/histor/store.py overlay/histor/witness.py /app/histor/
