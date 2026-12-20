# HISTOR lineage leaves and the freeze of the old log — 2026-12-13

Owner: «да, сделай отметку о предшественнике при заморозке» (after: «если мы переходим на новый зачем нам вести
старый?»). Code in HISTOR 0.14.8 (`histor/lineage.py`, spec `docs/spec/transparency-log.md` §3.4). Nothing was written
to either log yet; this file is the procedure for the switch.

## What is in the code

- `histor lineage successor`: the old log's **last** leaf, signed by the old key, names `logs.modelmarket.dev/log/v2`,
  its vkeys and a v2 checkpoint (signature checked). After it the old log refuses every append (`LogFrozen` in
  `Logbook.append`, read from the `lineage_successor` meta row in the same transaction as the append).
- `histor lineage predecessor`: a leaf of v2, signed by the v2 key, with the old log's final checkpoint and the
  witnesses whose cosignatures on it verified (`--min-cosigners`). A configured witness whose line fails stops it.
- Both: one of each per log, `--dry-run`, leaf proven and served like a label (`target_id` null, `methodShort`
  `successor` / `predecessor`). Tests: `tests/test_lineage.py` (SQLite and PostgreSQL).

**2026-12-20:** run it as `python -m histor lineage …` inside the containers: the `histor` script imports the old wheel
in `/opt/venv`, whose `__main__` has no `lineage`. The switch itself is now `artifacts/histor-v2-takeover-2026-12-20/switch.sh`.

## The switch, in order (only after v2 is listed and its first external cosignatures are verified; owner's yes)

1. Roll 0.14.8 onto both logs (overlay kit as for 0.14.7: build FROM the running image, compare `live.sha`), then the
   MOMUS rebind for the main HISTOR. Its only change to the running path is the meta lookup in `Logbook.append`.
2. Old log: stop new entries — `HISTOR_CRAWL_INTERVAL_S=0`, `HISTOR_REMOTE_INTERVAL_S=0`, recreate, wait until
   `/health` shows `crawl_running: false` and the tree size stops moving.
3. Fetch v2's checkpoint (`https://logs.modelmarket.dev/log/v2/checkpoint`) and vkey (v2 `/api/v1/issuer`
   `checkpoint.vkey`, plus `checkpoint.mldsa44.vkey` if present); look at both. In the old container:
   `histor lineage successor --checkpoint v2.note --log-vkey <v2 Ed25519 vkey> [--log-vkey <v2 ML-DSA vkey>] --dry-run`,
   then without `--dry-run`. Record leaf index and tree size (= leaf index + 1, the final head).
4. Let the witness push cosign the final head (15-minute timer). Fetch
   `https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned`, check its size is the final one.
5. In the v2 container: `histor lineage predecessor --checkpoint final.note --log-vkey <old Ed25519 vkey>
   --witnesses witnesses.json --min-cosigners 3 --dry-run`, then without. `witnesses.json` = the vkeys of the old log's
   witnesses (`deploy/witnesses.staging.json` + the Google staging key), checked by hand before use.
6. Start crawls on v2 (memory limit already 3 GiB), move pages and clients to it; v2's API becomes public (today only
   its checkpoint and tiles are). The old log keeps serving its pages, proofs, tiles and the final checkpoint.
   Owner's decision 2026-12-13: keep its witness push running at the unchanged final size — every 15 minutes for about
   two months after the switch, then once a day (change the timer). Fresh cosignatures show that the old log still
   ends at its final head; nothing new is signed.
7. After the old log's final backup is verified (restore test), drop its WAL standby slot. The WAL host then serves v2 only.
