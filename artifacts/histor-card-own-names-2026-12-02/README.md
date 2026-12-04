# HISTOR: a main card is not the list of an endpoint whose own card names other tools — rollout 2026-12-02

Found on homouniversalis.ai. `/mcp/diamond/server-card` names that endpoint and its 13 tools, as names without
schemas. The site's main card (`/.well-known/mcp/server-card.json`) lists the 4 tools of `/mcp` with schemas and, in
`endpoints`, names both `/mcp` and `/mcp/diamond`. HISTOR took the 4 as what `/mcp/diamond` declares and showed them
beside the 13 it serves.

Change (aicom main 554347574, `histor/cards.py`): when the endpoint's own card names its tools, a later card with
other tool names is `other-endpoint`; the verdict for the endpoint is then its own card, `no-tools`.

Rollout: overlay of `cards.py` on image 7c25667f. Tests in the new image: 25 passed, 8 skipped. Switched
07:28:40 UTC, image 11796f9f, tag `histor-histor:card-own-names-20261202` (`switch.log`).
A card is read again a day after its last read, so the recorded 4-tool sets go at the next read of each endpoint.

Rollback: `/root/histor-card-own-names-20261202/switch.sh rollback` on the HISTOR host (back to 7c25667f);
`/opt/histor/histor/cards.py` as it was is in `opt-prev/` there.
