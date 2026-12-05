# GAIA and ATLAS in the five ecosystem languages, with a switcher — 2026-12-05

Owner: «в гее должно быть 5 языков наших и переключатель, как в других проектах», «язык по дефолту должен быть
английский», «не только лендинг геи но и атлас так же».

## GAIA landing (iot.modelmarket.dev; gaia.modelmarket.dev redirects there)

It was English only. `gaia/frontend/src/i18n.tsx` (new): en/ru/es/fr/zh, the same pattern as ai-service-mesh's
LocaleContext + LangSwitcher; terms from `docs/localization-glossary.md` (product and policy names stay Latin: GAIA,
Metis, Pay-on-Verified). Translated: the subtitle, the legend, the tab title, the error line, and the 3D labels of the
scene (the verifier's name, the verdict ticker, the settled tally; the frame loop reads the language from a ref, and a
switch rewrites the two imperative labels at once). Chinese glyphs in the 3D labels load through troika's own font
fallback. Choice: `?lang=` in the address, then the language picked earlier in this browser (`gaia-lang`), otherwise
English; the browser's language is not used. Switcher: top-right pill of codes; on phones above the legend (the
Spanish legend spans the width).

Checked in the preview (desktop 1280 and phone 375, en/ru/es/fr/zh) and live after the rollout: new visitor gets
English, the switch changes every text and the tab title, the choice persists. The live bundle before the change was
built from main's code (a fresh build of main differs from it by 8 bytes of minifier naming; every app string matches),
so the rollout adds the languages only.

Rollout: overlay on the running image (`f6b7927`): `index.html` + `assets/` replaced
(`kit/gaia-frontend`, `build.sh` checked the running index.html), `rollout_container.py` with health
`http://127.0.0.1:5185/`. Live 12:4x UTC as `languages-20261205:gaia-gaia-frontend-1` (`e478973c`); previous container
`gaia-gaia-frontend-1-security-prev-1796473445764259187`. Compose pin `/root/aicom/gaia/docker-compose.yml` updated
(file before: `/root/languages-20261205/gaia-docker-compose.yml.before` on attested).

## ATLAS (atlas.modelmarket.dev)

It had all five dictionaries but no switcher: the language came from `?lang=` or the browser. Now `AtlasI18n.locale()`
reads `?lang=`, then the stored choice (`atlas-lang`), otherwise English; `AtlasI18n.mountSwitcher()` puts the same
pill of codes into the HUD next to the theme picker; a switch stores the choice and reloads, because map labels,
popups, the Analyst and MapLibre's controls read the locale when built. `lang.label` added in all five locales; cache
keys of the three files bumped. Tests: `atlas/tests/test_frontend_i18n.py` 5 passed (one new), package parity passed.

The app serves `atlas/_static` first (the packaged copy, synced with `scripts/sync_package_assets.sh`), so the first
roll (`languages-20261205`, /app/frontend/public only) changed nothing visible; the second (`languages-20261205b`,
`kit/atlas-static`) put the same files into `/app/atlas/_static`. The host had not received main's newer shell note and
canonical/OG tags (commit 55790eeb3); they go out with these files. Health `http://127.0.0.1:9330/health`. Previous
containers `atlas-atlas-1-security-prev-1796473475316062026` (original image) and `…-1796473633402481087`. Compose pin
`/root/claudecode/aicom/atlas/docker-compose.yml` updated (image line only; before:
`/root/languages-20261205/atlas-docker-compose.yml.before` on factory-vps).

Checked live: new visitor English; FR switched the header, the note and the layer list on live data; reset after.

### Header over the Layers panel (third step, `languages-20261205c`)

Owner, with a screenshot: «текст на меню наезжает». The shell note under the tag (from 55790eeb3) had no style, so it
rendered at the body size and the header grew past the side panels, which sat at a fixed `top: 72px`. The header's
height also changes with the window width and the language (the note and the HUD pills wrap). Now: the note is a
small muted `.note` (11px, up to 64ch); `atlas.js` measures the header and sets `--top-h`, which both side panels use
(fallback 104px); at ≤820px the header stacks (title and note full width, pills below). Cache keys `v=20261205e`.
Checked in the preview for en/ru/es/fr/zh at 1440, 1100 and 900px (panel top 10px below the header text every time)
and on a 375px phone; `atlas/tests` 5 passed. `kit/atlas-layout` put the four files into both `/app/atlas/_static`
and `/app/frontend/public` (running files checked equal to main before the build). Live 2026-12-05: health 200,
1280px header text ends at 118px, panel starts at 129px. Previous container
`atlas-atlas-1-security-prev-1796479455494967583`; compose pin -> `languages-20261205c` (before:
`/root/languages-20261205/atlas-docker-compose.yml.before-c`). Rollback: `rollout_container.py atlas-atlas-1 --image
languages-20261205b:atlas-atlas-1 --health http://127.0.0.1:9330/health` and restore the compose file.

## Rollback

GAIA: `cd /root/languages-20261205 && python3 rollout_container.py gaia-gaia-frontend-1 --image
aicom-security:gaia-gaia-frontend-1-nginx-1.31.9-r1-20261120 --health http://127.0.0.1:5185/` and restore the compose
file. ATLAS: the same tool on factory-vps with `--image aicom-security:atlas-skus-2a7fed1fb-audit2-20261202 --health
http://127.0.0.1:9330/health`, and restore its compose file.
