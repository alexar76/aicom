# modelmarket-hub (apex, 2026-12-12): the DYNAMIS market. Provider payouts, provider keys by wallet signature, market
# totals, the open-market federation pack, model royalties, relay answers checked against the relay's hybrid key.
# FROM the running hub image; these five files equal main.
ARG BASE
FROM ${BASE}
COPY files/aimarket_hub/credits.py files/aimarket_hub/api.py /app/aimarket_hub/
COPY files/aimarket_hub/hub_routes/dynamis_billing.py files/aimarket_hub/hub_routes/catalog.py /app/aimarket_hub/hub_routes/
COPY files/aimarket_hub/hub_routes/invoke_parts/local_delivery.py /app/aimarket_hub/hub_routes/invoke_parts/
RUN python3 -c "import sys; [compile(open(f).read(), f, 'exec') for f in sys.argv[1:]]" /app/aimarket_hub/credits.py /app/aimarket_hub/api.py /app/aimarket_hub/hub_routes/catalog.py /app/aimarket_hub/hub_routes/invoke_parts/local_delivery.py \
    && python3 -c "from aimarket_hub.hub_routes import dynamis_billing as b; assert b.PACK_MAX_RATE == 117187 and callable(b.verified_relay_answer)"
