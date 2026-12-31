# HELIOS: every episode shows its own product — 2026-12-26

Owner: «почему гелиос лепит однотипные видосы с одинаковым видеорядом», then «Да, исправь».

## Why

- `visuals_catalog._REPO` sends nine products (and any unknown one) to one file, `alien-monitor-hero.gif`. The episodes
  of 23 December (alien-monitor, 5 of 5 segments) and 26 December (aicom, 3 of 5, the opening one too) both showed it.
- The rule of 17 December (no product of the last three episodes) compares products, not pictures.
- "One screen per segment", also from 17 December, had screens for ARGUS only.
- Captions were unreadable: the font path existed only on macOS, so the Linux worker used Pillow's 10-pixel bitmap font.

## Change

- `final/`: 70 vertical screens (1080x1920): 69 of 15 products and one of the Pulse Terminal, taken from the live pages on 26 December with
  `capture.mjs`, chosen by eye with `pick.py` (the Pulse one by hand). HELIOS knows 12 of these products plus ARGUS (its five screens are from
  17 December); `histor`, `warden` and `skopos` are not in its knowledge base yet.
- The autopilot makes an episode only about a product with at least `MIN_SHOTS` = 4 screens of its own; the scout is
  told which these are. No such pitch: no episode until the next scout (`skipped_no_screens` in the result).
- An episode that opens with, or mostly shows, images of the last three episodes is dropped (`skipped_same_images`).
- The product asked for is first in the script; a product's next episode opens with the screen after its last opening.
- Captions: Arial Bold, else DejaVu Sans Bold, else Pillow's scalable default.
- Not covered: `helios` CLI commands run by hand still accept a product without screens.

## Checks

105 HELIOS tests pass. `trial.py` ran one editorial cycle on a copy of the data folder without the channel token: five
pitches, all of products with screens; the Metis episode showed four different screens; nothing was uploaded.
`render_again.py` rendered the same script after the caption fix.

## Roll (attested, 26 December ~10:50 UTC)

`helios-worker:screens-20261226`, built from the running `helios-worker:shots-20261217` with three files
(`Dockerfile`); kit `/root/helios-screens-20261226/`, screens copied to `/root/ecosystem-data/assets/`. Environment
equal before and after. To recreate the worker:

    cd /root/helios && docker compose -f docker-compose.yml -f docker-compose.isolated.yml \
      -f /root/helios-screens-20261226/compose-worker.yml up -d --no-deps --no-build helios-worker

Rollback: the same command with `/root/helios-shots-20261217/compose-worker.yml` last. Next scout: about 29 December 06:20 UTC.

New product or stale screens: add its pages to `capture.mjs`, pick, copy `<repo>-shot-NN.jpg` to the assets folder; no
rebuild is needed.

## The two look-alike episodes again (owner «Да, пересними»)

`rerender.py` queued both scripts with their products' own screens. In "The Map Legend" the Pulse Terminal's address is
now `pulse.modelmarket.dev`, in the voice and the description, and that line shows the Pulse screen
(`acex-shot-01.jpg`): the old address, `magic-ai-factory.com/pulse`, opened a blank page. `hide_old.py` made the old
videos private after checking that each replacement was public and processed with the same title.

| Old video, now private | New job | New video |
|---|---|---|
| ZwfO06FvZX8 (23 December) | job_20261226_a41d88a9 | qDm1m8C5miA |
| LSTaWuBjP9g (26 December) | job_20261226_09d9496a | PnEBXe6rA6A |

Checked 26 December ~10:55 UTC through the API: both new videos public and processed, both old ones private (the
read right after the change still said public, hence "after" in `hidden.jsonl`).

The worker's `worker.py` on attested is older than main: its `helios unpublish` puts a job back to
`awaiting_approval`, and auto-approve then publishes the video again. Until the worker is built from main, hide a
video the way `hide_old.py` does.
