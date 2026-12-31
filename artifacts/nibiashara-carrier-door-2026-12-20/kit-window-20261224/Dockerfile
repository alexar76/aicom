# okx-a2mcp (2026-12-24): the Ni Biashara pilot ends on 2027-01-07 UTC, two weeks from the paid test. Two files over the running image.
ARG BASE
FROM ${BASE}
COPY --chown=root:root files/ /app/src/
RUN node --input-type=module -e "const { NB_PILOT_UNTIL } = await import('/app/src/partners.js'); const { createApp } = await import('/app/src/app.js'); if (new Date(NB_PILOT_UNTIL).toISOString() !== '2027-01-07T00:00:00.000Z') process.exit(1); createApp({ publicUrl: 'https://modelmarket.dev' });"
