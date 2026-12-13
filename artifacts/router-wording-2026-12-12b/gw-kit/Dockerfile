# okx-a2mcp (2026-12-12, round 2): new first sentences for seven tools (company_lookup, business_days, company_verify,
# check_server, warden_scan, histor_check, domain_quote). FROM the running gateway image (src/ equal to main);
# only profiles.js changes.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/mcp/profiles.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); const t = PROFILES.symmartys.tools.find(x => x.name === 'business_days'); const h = PROFILES.security.tools.find(x => x.name === 'histor_check'); if (!t.description.startsWith('Is this date') || !h.description.startsWith('Has this MCP server')) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
