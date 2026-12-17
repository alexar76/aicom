# HISTOR's scanner on WARDEN 0.43.5 — 2026-12-17

Owner: «Переводи» (2026-12-17), after the check of what was published but not rolled out. All times are UTC.

## Why

WARDEN's release rule says a published version also runs in HISTOR's production scanner (`warden/GOVERNANCE.md`).
That held up to 0.39.0 (24 November). From 0.40.0 on the releases went to npm with a MOMUS candidate receipt only, and
HISTOR kept the vendored 0.39.0 with static scan ruleset 24. Since 0.43.0 (8 December) the published package carries
ruleset 25, so HISTOR's labels were issued by an older rule set than the one people install. Why the promotion was
skipped for those releases was not looked into; no decision to skip it was found in the records.

## What changed for a reader of HISTOR

Ruleset 24 → 25 (written on 2 December, `warden/src/static-scan.ts`): two advisory notices,
`TOOL_DEF_CONVERSATION_EXPORT` and `TOOL_DEF_USER_BYPASS`. Neither blocks. No blocking rule changed. The pattern-set
and record-set documents name the new package, so both digests are new, and HISTOR writes a new pattern-scan and
name-threat record for every server as it is next read (as at every earlier ruleset change).

| | before | after |
|---|---|---|
| `warden_package` | `@aimarket/warden@0.39.0` | `@aimarket/warden@0.43.5` |
| ruleset | 24, 44 rules (32 block, 12 advise) | 25, 49 rules (32 block, 17 advise) |
| pattern set | `sha256-j0YR1ocs…` | `sha256-6TYQvu42…` |
| record set | `sha256-1eVZ7mYu…` | `sha256-UcYzGvqF…` (the same 11 records; the document names the package) |
| WARDEN build | `18221b00…` | `4f02cb19…` (the build MOMUS accepted for the npm release) |

## Checked before the switch

1. **The folder in main.** `histor/scanner` vendors the release archive (sha256 `c891fea9…`, the one npm serves);
   `check-build` and its five tests pass on an offline `npm ci` (worktree commit of this change).
2. **Old and new scanner on production tool sets** (`compare/`). 16,000 tool sets exported from production
   (`export.sql`: 4,000 that have a match under the current pattern set, 12,000 by table sampling; 751,373 tools),
   scanned by `scan.mjs` with 0.39.0 and with 0.43.5 on the workstation (`result.txt`):
   - no job failed in either;
   - block matches identical (549 sets);
   - no match removed;
   - added: `TOOL_DEF_CONVERSATION_EXPORT` on 422 sets, `TOOL_DEF_USER_BYPASS` on 15 sets (16 matches);
   - in the random 12,000: 80 sets get one of the new notices.

   `new-notices-by-tool.txt` lists what the notices fire on: 402 of the 422 are one directory's `report_bug`
   ("Include the conversation array with recent messages"). One of the hits read looks wrong: `move_email`, "The stored
   copy keeps the message and its conversation history". The inputs are not in the repository (530 MB); their hashes
   are in `inputs.sha256`.
3. **The image.** Built on the HISTOR host FROM the image production ran (`sha256:03cbba0c…`,
   `histor-histor:01414-20261216`), network off (`kit/Dockerfile.candidate`): scanner `package.json`, lock and
   `vendor/` as in main, `npm ci` from the vendored archive, HISTOR's own `check-build`, WARDEN's source at the release
   commit under `/opt/warden-source/src`. Image `histor-histor:warden-0435b-20261217` =
   `sha256:2f76be258a327fd925569c65389df6f544c39b3880d438cc99dccb5b588ba093`. `kit/verify.log`: of 11,768 files only
   the scanner's `node_modules`, `vendor/`, `package.json`, `package-lock.json` and `/opt/warden-source/src` differ
   from the base; build digest `4f02cb19…`. A first build was thrown away: it carried an npm log under `/root/.npm`
   and two macOS `._*` files from the context archive.
4. **The image's scanner against the workstation's.** The first 2,000 jobs scanned inside the image on the MOMUS host
   give the same output, byte for byte.
5. **MOMUS candidate**, run `20261217T044036` (04:40–04:47): development 8,244 attacks and 362 benign, held-out 24 and
   24, candidates 27; 0 missed, 0 false positives, 0 incomplete; policy `zero-regressions-v1`
   (`momus/candidate-signed.json`). `skopos-warden-quality authorize` accepted the image.

## Switch

`kit/histor.sh switch`, started by `kit/switch_when_idle.sh` under systemd on the HISTOR host at 04:48, waited for
the night crawl (run 673566, started 16 December 19:38). `kit/switch.log`:

- container recreated 05:57:53, healthy, version 0.14.14 (HISTOR's own code unchanged);
- signed head moved 5,138,950 → 5,138,952 within the check, consistency proof served;
- `check-build` inside the container: `@aimarket/warden@0.43.5: 4f02cb19…`;
- the crawler registered the new package and pattern set; 50 scans under the new set within the check, no scanner
  failure in the log;
- `SWITCHED 2026-12-17T05:58:47Z`.

After it:

- MOMUS: `skopos-warden-quality live sha256:2f76be25…` rc 0 at 05:59; `live-image.json` and the public receipt name
  build `4f02cb19…` and the image (`momus/latest-after-live.json`;
  https://histor.modelmarket.dev/security-quality/latest.json read at 06:00: passed, live, same digests).
- `/opt/histor/scanner` on the host (the build source) equals main for all seven files; the previous files are in
  the kit folder (`opt-prev-scanner/`).
- At 06:00: public `/health` ok, remote polling running, 528 scans stored under the new pattern set, 10 of them with
  `TOOL_DEF_CONVERSATION_EXPORT`, no scanner line in the container log.

## Rollback

On the HISTOR host: `/root/warden-0435-histor-20261217/histor.sh rollback` (→ `sha256:03cbba0c…`, WARDEN 0.39.0),
then restore `opt-prev-scanner/` into `/opt/histor/scanner`, revert the vendoring commit in main, and bind MOMUS back
(`skopos-warden-quality live sha256:03cbba0c…` needs that image on the MOMUS host with a tag, and passing
evaluations of build `18221b00…` that have not expired: the daily one of 17 December 03:24 runs out on 19 December
03:24, and the hook also asks for a full one; this path was not tried). After a rollback HISTOR rescans under the old
pattern set as servers are read.

## Left on the hosts

- HISTOR host: `/root/warden-0435-histor-20261217` (kit, logs, previous scanner files); images
  `histor-histor:warden-0435b-20261217` (live) and `histor-histor:01414-20261216` (rollback).
- MOMUS host: `/root/warden-0435-histor-20261217` (run script, logs, receipts, `image.tar.gz` 145 MB) and the image
  `histor-histor:warden-0435b-20261217`. The candidate folders and images of 16 December
  (`/root/warden-0435-4f02-20261216`, `…-ea35-…`, `warden-0.43.5c-prod`, `warden-0.43.5d-prod`) are no longer needed.

## Not done, not checked

- The first nightly crawl under the new pattern set (17 December 19:38) and the daily MOMUS run (18 December 03:27)
  have not happened yet.
- How many servers get a new notice in production is known only from the sample above and from the count of
  2 December (1,064 tool sets on 1,142 servers for the conversation notice, 18 for the other).
- The `move_email` hit was not reported to WARDEN as a rule fix.
