# okx-a2mcp (2026-12-26): MCP Server Cards for the eight doors. Two files over the running image.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/ /app/src/
RUN node --input-type=module -e "const { CARDS } = await import('/app/src/mcp/card.js'); const { createApp } = await import('/app/src/app.js'); if (Object.keys(CARDS).length !== 8) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
