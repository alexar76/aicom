# HELIOS: one product screen per segment — 2026-12-17

Owner: «один визуал разный текст … проверь гелиоса и 4 видео последних пересними а с ютуба удали».

## Why every ARGUS video looked the same

- Calliope gave each segment the product's single hero (`visuals_catalog._REPO`): for `argus` that is
  `hero-demo-preview.gif`, the Magic AI-Factory dashboard, not ARGUS. Every segment of every ARGUS episode showed it.
- The editorial scout was shown published video ids, not topics; the winter season lists `argus` first, so ARGUS-3
  won five times in a row (12-05, 12-08, 12-11, 12-14, 12-17).

## Change (main 9a20886c2)

- `product_shots(repo, asset_roots)`: `<repo>-shot-*` images in the asset roots; `Calliope.diversify_visuals` puts
  them on the segments in order. Products without shots keep the old behaviour.
- `Calliope.recent_episodes()`: the last three Calliope episodes (not skipped); the scout is told them, and pitches
  whose first repo is among them are not enqueued (`skipped_recent_repos` in the run result).
- Tests: `helios/tests/test_product_shots.py`; 99 HELIOS tests pass.

## ARGUS screens (`final/`, sha256 in `final.sha256`)

Captured 2026-12-17 with local headless Chrome over CDP (`capture.mjs`, 540x960 at 2x = 1080x1920):
01 landing hero, 02 "ARGUS vs. that other agent", 03 cartoon scene 1 (WARDEN vs. a drainer MCP), 04 install,
05 chat demo with the WARDEN question typed. Not used: the chat demo's answer (it says it does not know WARDEN's
checks), the feature grid (wallet and lottery cards), cartoon scenes 2–4 (captured mid-transition, empty).

## Roll (attested)

- Worker image `helios-worker:shots-20261217` = `sha256:2d6f0257…`, built FROM the running
  `refresh8-20261213:worker` (`09ffffe9…`, tagged `helios-worker:pre-shots-20261217`) with only `calliope.py` and
  `visuals_catalog.py`; live copies equalled main before (`live.sha`). Recreated ~07:16 UTC with
  `-f /root/helios-shots-20261217/compose-worker.yml` (compose otherwise equal to the live container: env, mounts,
  command, read-only root, caps). Rollback: same command with the override's image set to
  `helios-worker:pre-shots-20261217`. The `helios` web container is unchanged.
- Shots copied to `/root/ecosystem-data/assets/` (`/data/assets`).

## Re-render (`rerender.py`)

Four new jobs from copies of the four scripts (`*-shots.yaml`), screens rotated so each episode starts differently:

| Old video | New job | New video |
|---|---|---|
| 2w8OBgg_Ono (12-08) | job_20261217_ed9486fb | WBbAv6LNLc0 |
| bHt7OnFvc10 (12-11) | job_20261217_ef31be3f | 0Y5BqPeNXzY |
| nKTQ-bcgyzs (12-14) | job_20261217_96f93ff2 | eUWQxYaR6QE |
| tCnLaUCHfgw (12-17) | job_20261217_822838cb | 0SdghQUvllQ |

They went **public** on upload (07:19–07:27 UTC): `HELIOS_AUTO_APPROVE=1` in the live environment, not 0 as recorded
on 11-05; checked only after the upload. Frames of the 12-17 re-render: five different ARGUS screens.

## Old videos deleted (owner «Да, удали все 4 старых видео ARGUS»)

`delete_old.py` (inside helios-worker, the channel's own token) first checked that each replacement was public,
processed and had the same title, then deleted 2w8OBgg_Ono, bHt7OnFvc10, nKTQ-bcgyzs and tCnLaUCHfgw (~08:40 UTC).
A minute later `videos.list` returned none of the four and the oEmbed page of tCnLaUCHfgw answered 404; the four
replacements are public. The old queue jobs keep their old video ids as history. The two earlier ARGUS videos
(XJfXnogf0XY "Anatomy", and "WARDEN Gate Chain") were not part of the request and stay.
