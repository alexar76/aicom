# okx-a2mcp (2026-12-12): new first sentences for lei_lookup and sanctions_screen on the symmartys/emporion door.
# FROM the running gateway image (src/ equal to main); only profiles.js changes.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/mcp/profiles.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); const t = PROFILES.symmartys.tools.find(x => x.name === 'lei_lookup'); if (!t || !t.description.startsWith('LEI lookup')) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
