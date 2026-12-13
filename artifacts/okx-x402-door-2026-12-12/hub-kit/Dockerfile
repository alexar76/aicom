# modelmarket-hub (apex, 2026-12-12): the Speech is Cheap transcription listing in the external directory and in
# market_search. FROM the running hub image; these three files equal main.
ARG BASE
FROM ${BASE}
COPY files/external_services.py files/mcp_gateway.py /app/aimarket_hub/
COPY files/terminal-home.html /app/terminal-home.html
RUN python3 -c "from aimarket_hub.external_services import external_references as r; rows=r('https://modelmarket.dev','transcribe this podcast'); assert [x['id'] for x in rows]==['speech-is-cheap-transcription'], rows"
