# okx-a2mcp (2026-12-13, round 3): business_days, company_lookup, company_verify, check_server and warden_scan open
# with their distinct facet. FROM the running gateway image (src/ equal to main); only profiles.js changes.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/mcp/profiles.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); const t = PROFILES.symmartys.tools.find(x => x.name === 'business_days'); const c = PROFILES.security.tools.find(x => x.name === 'check_server'); if (!t.description.startsWith('Is the stock exchange') || !c.description.startsWith('Check an MCP server without')) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
