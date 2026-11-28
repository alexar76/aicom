# FROM the running apex image (adsb-availability-20261128-r3; its a2a.py, api.py and hub_routes/agents.py equal main
# 524e9e6e2): the Agent Card is signed by the hub key (A2A 1.0 §8.4, EdDSA, kid = did:web key, jku = /.well-known/jwks.json)
# and lists the featured skills AIMARKET_A2A_FEATURED_SKILLS names.
ARG BASE
FROM ${BASE}
COPY files/a2a.py /app/aimarket_hub/a2a.py
COPY files/api.py /app/aimarket_hub/api.py
COPY files/hub_routes/agents.py /app/aimarket_hub/hub_routes/agents.py
