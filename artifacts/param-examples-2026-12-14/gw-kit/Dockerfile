# okx-a2mcp (2026-12-14): an example value on every parameter a model fills from the task. FROM the running gateway image (src/ equal to main); only profiles.js changes.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/mcp/profiles.js /app/src/mcp/
RUN node --input-type=module -e "const { createApp } = await import('/app/src/app.js'); const { PROFILES } = await import('/app/src/mcp/profiles.js'); const f = PROFILES.symmartys.tools.find(x => x.name === 'fx_rate'); const c = PROFILES.security.tools.find(x => x.name === 'check_server'); const w = PROFILES.weather.tools[0]; if (f.inputSchema.properties.date.examples?.[0] !== '2026-12-11' || !c.description.startsWith('Check an MCP server without') || !w.inputSchema.properties.city.examples) process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
