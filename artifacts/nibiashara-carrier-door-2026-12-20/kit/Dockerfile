# okx-a2mcp (2026-12-20): check_carrier on the x402 door, /tools/mcp/x402 (Ni Biashara FMCSA quotes for the pilot;
# the caller pays the provider). FROM the running gateway image, whose src/ and vendor/ equal main 20c4db673;
# only these three files change.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/partners.js /app/src/
COPY --chown=root:root files/mcp/profiles.js files/mcp/pages.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); if (!PROFILES.x402 || PROFILES.x402.tools.map((t) => t.name).join() !== 'transcribe_audio,check_carrier') process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
