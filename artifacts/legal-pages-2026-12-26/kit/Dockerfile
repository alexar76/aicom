# okx-a2mcp (2026-12-26): links to /terms and /privacy, and the tools privacy page names the monitor's 90 days. Seven files over the running image.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/ /app/src/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); createApp({ publicUrl: 'https://modelmarket.dev' });"
