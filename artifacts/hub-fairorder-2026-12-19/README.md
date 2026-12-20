# Hub 3.23.1 on all six hubs: outside sellers first in the catalogue, sellers take turns · 19 December 2026 UTC

Owner, 19 December, about the market:
- On Machina: «машин на маркете не надо наверх поднять? выше наших» (should Machina move up, above our own offers?).
- On agent-exec: «надо както справедливо распределить» (its offers should be spread fairly).
- Then: «Yes, make and roll it».

## What was wrong

The catalogue on the home page sorted offers alphabetically by seller name (`sortCaps`). On 19 December it held 350
offers, and only two sellers in it were not ours:

- agent-exec (33 offers) filled rows 1–33, for no reason other than its name starting with "ag".
- Machina (8 offers) sat at rows 296–303, behind our own GAIA, HESTIA, Oracle Family and Independent.

The search API (`/ai-market/v2/search`) already mixed sellers. Only the page sorted them back into one block per seller.

## The change (main 7da8b61a2, hub 3.23.1)

`terminal-home.html` now orders the catalogue in three steps:

1. Sellers that are not the operator's own come first; the operator's own come after them.
2. Within each group, sellers take turns: one offer each per round.
3. A seller with deliveries in the last 30 days opens the round. The rest take turns opening it, one step each UTC day,
   the same for every visitor.

Which sellers are the operator's own is the new hub setting `AIMARKET_MARKET_OWN_SELLERS`:
- It holds hosts, and a host also covers its subdomains.
- The hub writes it into the page as `window.__HUB_OWN_SELLERS` (`config.py`, `hub_routes/pages.py`).
- On our hubs it is `modelmarket.dev independentai.network attestedmemory.net magic-ai-factory.com`.
- On the five container hubs it is set by `ENV` in the overlay image; on Independent, by its systemd drop-in.

I ran the new order on the 350 live offers before the roll:
- Rows 1–41 are agent-exec and Machina, taking turns.
- All eight Machina offers fall within the first 16 rows.
- Our own offers start at row 42.

Tests:
- The full hub suite: 4,562 passed, 70 skipped.
- `terminal_caps_order.test.cjs`: 7 tests that run the page's own code.

## How each hub got it

| Hub | Unit | Switched (UTC) | Home page | Rollback |
|---|---|---|---|---|
| modelmarket.dev | factory-vps `modelmarket-hub` | 15:26:32, right after a payout run; only `themis` borrows the netns | main's file (both copies) | container `modelmarket-hub-security-prev-1797693993654347236`, image `sha256:b2101094…`, database copy `/root/hub-backups/modelmarket-hub-pre-fairorder-20261219T152632Z.db` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 15:30:08 | its own page + patch | `modelmarket-hub-uni-security-prev-1797694210730352469`, image `sha256:74e287a3…`, `…uni-pre-fairorder-20261219T153008Z.db` |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 15:30:32 | its own page + patch | `signal-hunt-hub-1-security-prev-1797694233661263820`, image `sha256:e3ad016d…`, `…signal-hunt-hub-1-pre-fairorder-20261219T153032Z.dump` |
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | 15:30:56 | its own page + patch | `modelmarket-hub-security-prev-1797694257532512086`, image `sha256:54743767…`, `…modelmarket-hub-pre-fairorder-20261219T153056Z.db` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | 15:31:19 | its own page + patch | `attested-memory-hub-hub-1-security-prev-1797694280697916714`, image `sha256:fdbaa4cf…`, `…attested-memory-hub-hub-1-pre-fairorder-20261219T153119Z.dump` |
| independentai.network/hub | indep `independentai-hub.service` | 15:32:20 | its own page + patch | `bash indep_fairorder.sh rollback` (back to venv `hub-llms-acex-20261218`) |

Before each build, every file the roll touched was compared with main:

- **`pages.py`, `config.py`, `__init__.py`:** on all six hubs they equalled main as it was before this change. They
  went in whole.
- **Home page on the apex:** equalled main; replaced with main's new file.
- **Home page elsewhere:** uni, hunt, Attested and Independent run one older page (`0d485545…`), the canary another
  (`97996846…`). These pages received only this change:
  - `patch_home.py` replaces the old `sortCaps` and adds the own-sellers line.
  - Applied to main as it was before the change, the patch gives main after the change byte for byte, so it carries
    exactly the change in main.
  - The rest of these pages is untouched. They are still older than main (see "Not done").

The kit on each host is `/root/hub-fairorder-20261219`. It reuses `build.sh` and `roll_hub.sh` from the 18 December
kit, with its own `expect` files (copied here). The build refuses to run when a running file is not the one the change
was made from.

The smoke test passed on every new image and venv and failed on every old one.

Container hubs were swapped with `rollout_container.py`, after a database backup. That tool drops variables the old
container inherited from its old image, so the new image's `ENV` supplies the setting.

## Checks after the roll

- From outside, all six hubs answer health `ok` 3.23.1.
- The page carries the setting and the new order on five hubs.
- On hunt, `hunt.modelmarket.dev/` is the Signal Hunt site itself. The hub behind it serves the new page (checked on
  127.0.0.1:9084).
- No restarts, no tracebacks.
- The next publisher payout run after the apex roll succeeded.
- In a browser on modelmarket.dev, the first 18 rows of the catalogue were agent-exec and Machina, alternating.
- These apex pages answer 200: `/`, `/mcp`, `/start`, `/developers`, `/services`, `/tools/`,
  `/.well-known/ai-market.json`, `/llms.txt`.

## Not done

- **Home pages on the other five hubs.** uni, hunt, the canary, Attested and Independent still run home pages older
  than main, as before:
  - The 16–17 December page changes of other sessions went to the apex only.
  - Attested and Independent keep their own pages by design.
  - Main's `/favicon.svg` line would point at nothing on those hosts.
- **`server.json`.** It still says 3.23.0, because it is the registry entry for the PyPI release. 3.23.1 is not on
  PyPI; publishing it is the colleague's step.
