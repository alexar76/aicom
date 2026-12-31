ARG BASE
FROM ${BASE}
COPY --chown=root:root files/ /app/src/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); const scan = PROFILES.security.tools.find(t => t.name === 'warden_scan'); if (scan.inputSchema.properties.tools.maxItems !== 500 || scan.openWorldHint !== false) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
