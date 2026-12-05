# ATLAS accessibility fixes — 2026-12-05

Owner: «проверь качество безопасность доступность» after the 12-05 language/header work (record
`artifacts/gaia-atlas-languages-2026-12-05`), then «Да, исправь» for the three small findings:

1. Language buttons were 31×23 CSS px, under the 24 px target of WCAG 2.5.8. Now `min-height: 28px`, `min-width:
   32px`, padding 6px 9px (`themes.css`): 33×28 live.
2. On phones (≤820px) the Analyst button (`.ai-fab`, 52px at right 12px) covered the counts column of the Layers
   list. The panel now ends at `right: 74px` (`atlas.css`), beside the button; MapLibre's zoom buttons, which were
   behind the panel before, are visible in that strip too.
3. Theme names were English in every language. `theme.name.<id>` in all five locales (`i18n.js`, 110 keys each);
   `theme.js` uses them with the English name as fallback.

Cache keys `v=20261205f` for themes.css, atlas.css, i18n.js and theme.js (theme.js was `20260813a`); atlas.js
unchanged (`20261205e`). Synced to `atlas/_static` with `scripts/sync_package_assets.sh`. Tests:
`test_frontend_i18n.py`, `test_package_assets_parity.py`, `test_packaged_catalogs.py` 10 passed (the rest of
`atlas/tests` needs Python 3.11+, the Mac's 3.9 cannot collect it).

## Rollout (factory-vps)

`kit/atlas-a11y`: Dockerfile FROM the running image + the six files into `/app/atlas/_static` and
`/app/frontend/public`; `expect.txt` checked by `kit/build.sh` (running files equal main `692c03be8` before the
build). `rollout_container.py atlas-atlas-1 --image a11y-20261205:atlas-atlas-1 --health
http://127.0.0.1:9330/health`: healthy, image `sha256:e36ad7d1…`; previous container
`atlas-atlas-1-security-prev-1796504809909261165` (image `languages-20261205c:atlas-atlas-1`). Compose pin
`/root/claudecode/aicom/atlas/docker-compose.yml` → `a11y-20261205:atlas-atlas-1` (before:
`/root/atlas-a11y-20261205/atlas-docker-compose.yml.before`); `docker compose config -q` passes.

Checked live: ru and fr at 375px and 1280px, buttons 33×28, no overlap of button and panel, theme names translated
in the button and the menu, no horizontal scroll. After the restart the readings refill from zero (health `ok`,
1133 stations, cached readings growing, 0 poll errors); the page shows "starting" for the first seconds.

## Rollback

`cd /root/atlas-a11y-20261205 && python3 rollout_container.py atlas-atlas-1 --image languages-20261205c:atlas-atlas-1
--health http://127.0.0.1:9330/health`, then restore the compose file from the `.before` copy.
