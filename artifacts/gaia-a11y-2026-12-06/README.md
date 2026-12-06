# GAIA landing: links, scene description, pause, larger buttons — 2026-12-06

Owner: «проверь гею тоже», then «Да, исправь всё» / «Недостатки - исправляй». Findings of the check (12-05 evening,
iot.modelmarket.dev after the 12-05 language rollout): no link anywhere on the page; the 3D scene had no text
alternative; language buttons 30×21 px (under WCAG 2.5.8's 24 px); the animation never stopped and ignored
prefers-reduced-motion (WCAG 2.2.2).

## Change (`gaia/frontend/src`)

- `App.tsx`: the title overlay is a `<header>` with a `<nav>`: live sensor map (ATLAS), capabilities and prices
  (`/ai-market/v2/manifest`, JSON), source and docs (github.com/alexar76/gaia), AIMarket hub. A pause button
  (`aria-pressed`); `usePaused()` starts paused when the system asks for reduced motion and follows changes. The
  scene sits in `<main>` as `role="img"` with a translated label and a visually hidden description
  (`aria-describedby`).
- `CosmicCanvas.tsx`: `paused` → `frameloop="demand"`, no auto-rotate; `motion.paused` is read by the scene.
- `scenes/gaia.tsx`: the frame loop returns early while paused (after three setup frames, so a reduced-motion
  visitor still sees the scene laid out). Without this the troika labels, rewritten every frame, kept requesting
  frames and "demand" never stopped (checked: values kept changing).
- `i18n.tsx`: nav, link, pause/play, scene label and description in en/ru/es/fr/zh.
- `index.css`: links and pause button (min-height 28px, focus outline), `.sr-only`, language buttons min 32×28.

Built in gVisor on competing-lab (`histor-node:22`, `npm ci --ignore-scripts`, `tsc --noEmit` clean, `vite build`);
the build folder was removed afterwards. Checked from the build: ru at 375 px, es at 1280 px; pause freezes the frame
(same values 4 s apart), play resumes; reduced-motion start (app remounted with matchMedia emulated) shows a still,
laid-out scene and "Play". Headless Chrome on the Mac draws no WebGL, so screenshots there are black either way.

## Rollout (attested)

`kit/gaia-frontend` (Dockerfile FROM the running image, index.html + assets replaced; the built `dist/` is not kept
in git) with `build.sh` (running index.html = `09eed4ef…`, the 12-05 build) and `rollout_container.py
gaia-gaia-frontend-1 --image a11y-20261206:gaia-gaia-frontend-1 --health http://127.0.0.1:5185/`: healthy, image
`sha256:ba97ff66…`; previous container `gaia-gaia-frontend-1-security-prev-1796540562702697286`. Compose pin
`/root/aicom/gaia/docker-compose.yml` → `a11y-20261206` (before: `/root/gaia-a11y-20261206/gaia-docker-compose.yml.before`).
The host nginx still injects the crawler text and description into the served index.html (spa-text-iot, 11-29).

Live 2026-12-06: fr page shows the four links (manifest 200), pause button, scene label, buttons 28px high, no
console errors.

## Rollback

`cd /root/gaia-a11y-20261206 && python3 rollout_container.py gaia-gaia-frontend-1 --image
languages-20261205:gaia-gaia-frontend-1 --health http://127.0.0.1:5185/`, then restore the compose file.
