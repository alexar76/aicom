# modelmarket-hub (apex, 2026-12-20): the Ni Biashara carrier check in the external directory and in market_search.
# FROM the running hub image (hub-fairorder-20261219), whose modules equal main 20c4db673; these three files change.
ARG BASE
FROM ${BASE}
COPY files/external_services.py files/mcp_gateway.py /app/aimarket_hub/
COPY files/terminal-home.html /app/terminal-home.html
RUN python3 -c "from aimarket_hub.external_services import external_references as r; rows=r('https://modelmarket.dev','check a trucking company by USDOT'); assert [x['id'] for x in rows]==['nibiashara-carrier-check'], rows; assert [x['id'] for x in r('https://modelmarket.dev','transcribe this podcast')]==['speech-is-cheap-transcription']"
