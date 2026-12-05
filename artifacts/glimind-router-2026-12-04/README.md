# Glimind router before and after the door rewording of 2026-12-04

Measure for growth point 1 of `PromoMaterials/outreach/outside-signals-2026-12-04.md` and for the blog/DEV.to post of
2026-12-12 («An agent router never picked our MCP tools. Rewording them moved one task in six»).

The gateway reworded the first sentence of the business-facts door's tools and of `package_check` / `check_server`
(b605bc51d, live 2026-12-04 05:46:26 UTC), and described the twelve undescribed parameters. `weather_now` was not
changed and serves as a rough control.

## Files

- `probe.py` — one reading: the six tasks to `GET https://glimind.com/v1/route?task=…&fallbacks=5`, keyless, raw answers
  stored in `readings/<UTC>.json`. Run once a day from one address; never from a second host to get round the
  preview's daily allowance.
- `readings/20261205T115047Z.json` — first stored reading. Only `check if an npm package is malicious` lists ours:
  `dev.modelmarket/coding-agents` `package_check`, fallback 4 (similarity 0.621, relevance 0.773).
- `readiness/20261205T115214Z-<entry>.json` — `/v1/readiness` answers for the six entries (daily score history;
  symmartys 84 → 94, emporion 83/84 → 93, new note `stability.breaking`: 10 schema changes in 30 days).
- `probes/` — the 2026-12-04 10:15 UTC attempts of another session; every one answered `daily_preview_used`.

Not stored: the 2026-12-04 05:22 UTC reading (none of six lists ours) and the reading shortly after 05:46 (npm lists
package_check); both are recorded in the outside-signals report and in commit 8bfcc1ab9.

## Router calls

factory-vps nginx (logs in UTC−5), 2026-11-21 to 2026-12-05 11:56 UTC: no request with `glimind` in the user agent
other than `SentinelOracle/0.1` (liveness; 5,776 in the 24 h from 2026-12-04 05:00 UTC).

## Daily readings 2026-12-06 to 2026-12-11

Owner 2026-12-05 «Разрешаю таймер». factory-vps: `glimind-route-probe-mm.timer` (06:00 UTC daily) runs
`/root/glimind-route-probe-20261205-mm/probe.py`; readings land in `/root/glimind-route-probe-20261205-mm/readings/`.
The service's ExecCondition stops it after 2026-12-11. The 2026-12-05 reading was taken from the Mac; from 12-06 on
only factory-vps reads, one address. The post no longer promises daily readings (owner «убирай обещание»), so nothing has to be done with them before 2026-12-12; they are kept for a possible follow-up. Remove afterwards: `systemctl disable --now glimind-route-probe-mm.timer` and the two unit files.

