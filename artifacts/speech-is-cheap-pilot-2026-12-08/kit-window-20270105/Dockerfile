# okx-a2mcp (2026-12-24): the second Speech is Cheap window, 5 to 19 January 2027 UTC, tag on user traffic only. Three files over the running image.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/ /app/src/
RUN node --input-type=module -e "const { SIC_PILOT_FROM, SIC_PILOT_UNTIL } = await import('/app/src/partners.js'); const { createApp } = await import('/app/src/app.js'); if (new Date(SIC_PILOT_FROM).toISOString() !== '2027-01-05T00:00:00.000Z' || new Date(SIC_PILOT_UNTIL).toISOString() !== '2027-01-19T00:00:00.000Z') process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
