# English by default: where it is live (2026-12-22)

Owner: «английский по дефолту», then «Да, выкатывай». Code: main b6ac48320 (46 front-ends). Every site picks its
language from the address (`?lang=` or the path), then from a choice the visitor made, and otherwise uses English.

## Live

- 2026-12-21:
  - ecosystem atlas;
  - WARDEN (the page also moved from 0.26.0 / ruleset v19 to 0.43.5 / v25);
  - use.modelmarket.dev (the release version was bumped so cached scripts are refetched);
  - SKOPOS;
  - verify.modelmarket.dev.
- 2026-12-22, factory-vps: dolos, domains (`assets/kit.js`), the ARGUS landing, ARGUS dispatch (`station.js`), the
  eSIM landing (`landing.js`), the symmartys landing.
  - Each live file equalled main before the change; a copy of each is in `/root/nginx-robots-20261221/`.
  - Their caches last 5–60 minutes.
- 2026-12-22, METIS landing (skopos-vps `/var/www/metis-landing/index.html`):
  - the live copy differs from main for older reasons, so only the browser-language line was replaced in place;
  - the previous file is `.index.html.before-en-default-20261222`.
- 2026-12-22, HISTOR desk: with HISTOR 0.14.20 (`artifacts/histor-01420-2026-12-22/`).

## Not live yet: the page is inside a service image, so it goes with that service's next roll

- hub home and `/start` (modelmarket.dev): `terminal-home.html`, `static/start.html`;
- THEMIS landing;
- HESTIA: landing and console;
- DIOSCURI landing;
- HELIOS;
- ARGUS public chat (`argus-web`);
- playground;
- Alien Monitor, Pulse, MOMUS frontend, HEPHAESTUS studio, PLATON (both copies), Signal Hunt, service mesh;
- DYNAMIS relay (`site.js`, `earnings.js`);
- the Emberline desk;
- the GAIA owner page;
- aimarket-widget demos.

## Nothing to deploy

The live pages of atlas.modelmarket.dev, iot.modelmarket.dev (GAIA), pantheon, dynamis.modelmarket.dev and
service-mesh never read the browser language. The repository files changed there are not what those addresses serve.

## Left out on purpose

PingBlip, independent/*, saas-landing, the factory storefront `web/frontend` (its server reads Accept-Language), the
DYNAMIS provider's local panel.
