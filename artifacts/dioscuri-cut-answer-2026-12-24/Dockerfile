# FROM the image the dioscuri container runs (c907f0ee, aicom-security:dioscuri-ws-20261205): two compiled files of
# aicom main ff80ed14f. core/llm.js: an answer cut at max_tokens is asked for once more with a larger budget.
# adapters/telegram.js: the guard for a bot without a username (Dependabot bumps of e38a2ab54), the one file in which
# the running image was behind main.
ARG BASE
FROM ${BASE}
COPY --chown=node:node dist/core/llm.js /app/dist/core/llm.js
COPY --chown=node:node dist/adapters/telegram.js /app/dist/adapters/telegram.js
LABEL org.opencontainers.image.revision=ff80ed14f
