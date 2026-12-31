# AI-Factory YouTube channel — 2026-12-22

Owner, in order: «останови хелиос и скрой старые ролики, оставить десяток лучших»; then «а что если просто новый
канал сделать?»; then «а этот оставить с гелиосом» / «ну должен же гелиос куда-то постить?».

Channel before: 1,176 videos (1,148 public), 9,943 views, median 2 per video, 29 likes in total, up to 96 uploads a day.

- HELIOS worker stopped 19:58 UTC (restart policy set to no), then started again ~20:05 UTC with `unless-stopped`
  when the owner chose to keep this channel for HELIOS. `HELIOS_AUTO_APPROVE=1` is unchanged (uploads go public).
- `plan.json`: ten kept (most viewed, one per title) and 1,138 to hide. `hide.py` (runs in the `helios` container,
  newest first, ≤180 a run because videos.update costs 50 of 10,000 daily quota units) made **154** videos private
  20:00–20:05 UTC, then was stopped on the owner's change of plan. `changes.jsonl` lists each with its status before.
- `undo.py` restores every video in `changes.jsonl` to its previous status. Nothing was deleted. No timer was set up.

## 2026-12-23: seven Shorts public again

Owner: «шортсы вот эти на скрине верни», «только шортсы, полные не надо», «там их 7». Public again since 18:02 UTC, checked
without an account (oEmbed 200): jfFCzKZwHcA, hxH9_UANz5Q, gC0351l84PA, Sj9arU_VTZU, 0SdghQUvllQ, eUWQxYaR6QE, 0Y5BqPeNXzY.
`restore_pilots.py` first opened ten horizontal pilot videos as well (`restored.jsonl`, 17 rows); `rehide_full.py` made those
ten private again within about a minute (`rehidden.jsonl`, oEmbed 403). The other 137 of the 154 were not touched.
`undo.py` would open all 154, so do not run it as is.
