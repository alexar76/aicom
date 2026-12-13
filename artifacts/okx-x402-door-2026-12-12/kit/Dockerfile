# okx-a2mcp (2026-12-12): the x402 door, /tools/mcp/x402, with transcribe_audio (Speech is Cheap quotes; the
# caller pays the provider). FROM the running gateway image; source equal to main except these files.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/partners.js files/app.js /app/src/
COPY --chown=root:root files/mcp/profiles.js files/mcp/pages.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); if (!PROFILES.x402 || PROFILES.x402.tools[0].service !== 'transcribe-quote') process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
