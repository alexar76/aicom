# CrawlCheck continuity observe week, 2026-12-02 to 2026-12-09

Emmanuel Orta (CrawlCheck) asked for a week of his tool-interface continuity check on live servers; the owner approved
it on 2 December. The check ran on my-vps (`/var/lib/crawlcheck-observe-20261202`) every 30 minutes from 2 December
15:09 UTC to 9 December 15:07 UTC, against two servers HISTOR also reads: localstreet (`https://localstreet.co.uk/mcp`)
and profitcollector (`https://mcp.bakhour.ca/mcp`). @crawlcheck/sdk 1.16.0 for the whole week, mode "observe", the
lockfiles of the first run as baseline, never re-approved. All times are UTC.

## Files

- `crawlcheck-observe-week.tar.gz` (sha256 `63bf09e4…b0d1`): the week as copied from the host. `runs/` (one line per
  check), `records/` (CrawlCheck's continuity records as written), `locks/` (the two baselines), `would-pause.jsonl`
  (the six records whose `would` is pause or pause_tool), `histor-reads.tsv` (HISTOR's reads of both servers in the same
  window, from its `observations` table), `observe.mjs`, a README. The record and run files have the same SHA-256 as on
  the host.
- `summarize.py`: prints every number below from the unpacked folder (standard library only).
- `summary.txt`: its output of 2026-12-09.

## The week

| | localstreet | profitcollector |
|---|---|---|
| Checks | 338 | 338 |
| Got the baseline list | 338 (15 tools) | 97 (31 tools, last 4 Dec 14:37) |
| Got another list | 0 | 6 (25 tools: 4 Dec 16:07, 17:07; 7 Dec 18:37, 19:37, 20:07, 21:07) |
| HTTP 502 | 0 | 235 |
| "unchanged" records | 338 | 97 |
| would pause / pause_tool | 0 | 4 `response_malformed`, 2 `pause_tool` |
| `decision_refused` (would deny) | 338 | 338 |
| Connect decision | unsupported ×9, require_confirmation ×329 | unsupported ×7, require_confirmation ×305, block ×26 |
| HISTOR's reads in the window | 315, one digest | 13: 31 tools ×6, 25 tools ×1, 502 ×6 |

- 336 checks per server came from the timer and two were started by hand on 2 December (15:09 and 15:22).
- All six would-pause records belong to the six checks that got the 25-tool list. The two `pause_tool` records carry
  the whole difference (1 tool added and 8 descriptions changed, each pause_tool; 7 tools removed, each proceed), the
  same split as HISTOR's change 274530. The four `response_malformed` records are the SDK 1.16.0 case fixed in 1.16.3:
  the wrapper's own `tools/list` threw during connect, while our `listTools` on the same client got 25 tools right
  after. No would-pause on a list that had not changed: 435 baseline-list checks, 435 "unchanged" records.
- Every `decision_refused` record comes from the harness: it passed no `confirm()`, so `require_confirmation` counted
  as a refusal. For mcp.bakhour.ca the decision was `block` in 26 checks: 4 December 14:37 (the server still answered
  with the unchanged 31-tool list; the first 502 came at 15:07), 17:07 and 18:37, then 23 between 7 December 16:07 and
  9 December 04:07.
- The 235 checks that got 502 on connect have only the decision record.
- HISTOR and the check agree on every digest: localstreet `sha256-XeZAmFyU+thp1sHfqMdp8dxCw4JwfIobwYfdDfd8Qng=`
  (extras `sha256-mwrSzv3WynlI9PfSj4lwL3tGsFYUNQHpwJTDMrgROzg=`), profitcollector 31 tools
  `sha256-Zu1gAwMYXklDyRep0EeS1jR4q+VWynQSJuRSDTRzjk4=` and 25 tools `sha256-QWKUVxFHm1/fq/fmbggQkJDiAP5esGlcTQ+3hz5uJIw=`.
- localstreet did not change in the week. HISTOR's last change for it is 2 December 13:04:38, two hours before the
  baseline (changes on 1 December 22:16 and 2 December 12:00, 12:34, 13:04). The mail of 2 December had said its
  descriptions change on almost every read; that held until 12:34 that day.
- HISTOR missed the four 25-tool reads of 7 December: on a failing server it backs off, and it had no read of
  profitcollector between 6 December 19:20 and 8 December 12:06.
- HISTOR read localstreet every 30 minutes during the week because the server had changed at least twice inside seven
  days (`remote_changed_interval_s`, `remote_change_window_s` in `histor/histor/config.py`). The last such read was
  9 December 12:36:28; it is now on the six-hour interval.

## WARDEN's lock beside CrawlCheck's

`npx -y @aimarket/warden@0.43.0 scan --project --lock warden.lock.json --update-lock` in a gVisor container
(`node:22-alpine`) on my-vps, `/root/warden-lock-check-20261209`, 9 December 15:46: localstreet allowed, 15 tools,
`mtlDigest` `sha256-XeZAmFyU+thp1sHfqMdp8dxCw4JwfIobwYfdDfd8Qng=`, equal to `tool_set_digest.contract.digest` and
`jcs_v1.tools_sha256` in CrawlCheck's lock and to HISTOR's digest; profitcollector answered 502 and is not in the lock.
On 2 December (WARDEN 0.42.0, `/root/warden-lock-check-20261202`) both servers matched.

## The extension

Emmanuel's mail of 9 December: 30 more days, one server in enforce, the week's records, and whether CrawlCheck may name
HISTOR publicly. The owner said yes to the extension, localstreet to enforce, and yes to the naming once the sentence
is agreed. Another session set the extension up at 05:57 UTC: `/var/lib/crawlcheck-continuity-20261209` on my-vps,
units `crawlcheck-continuity.service` and `.timer`, `crawlcheck-continuity-stop.timer` (8 January 2027 15:15 UTC),
SDK 1.16.4, the same lock files (compared byte for byte). First check, 15:37: localstreet in enforce, connect
confirmed by the harness, one record "unchanged", enforced true; profitcollector 502, only the decision record.

## The mail

The owner sent the other session's draft, `22-crawlcheck-week-summary-email.txt`, on 9 December (he pasted the sent
text at 15:59 UTC). Three statements in it are looser than the records above: "block" three times (26 in the
records, three of them while the server answered, and "unsupported" in the first seven checks), 320 HISTOR reads of
localstreet (315 inside the window), and HISTOR reading profitcollector "about once every 18 hours" (no read between
6 December 19:20 and 8 December 12:06). The mail went out without its attachment. The follow-up of the same day (`23-crawlcheck-week-records-followup.txt`,
draft, the owner sends it) carries the archive and corrects the first two figures. Its attachment,
`23-attach-this/crawlcheck-observe-week-2026-12-02.zip`, is the content of the archive in this folder with
`observe.mjs` renamed to `observe.mjs.txt`: Gmail refuses archives that hold script files.

Two drafts existed, in `PromoMaterials/outreach/warm-circle-2026-11-28/`. The owner asked two sessions for
the summary in the same minutes. `22-crawlcheck-week-summary-email.txt` (attachment
`crawlcheck-continuity-week-2026-12-02.zip`) is the other session's. `22b-crawlcheck-week-summary-email.txt`
(attachment `crawlcheck-observe-week.tar.gz`) is this session's and was not sent: it keeps the other draft's points and follows the
records where the two differ (315 reads inside the window, not 320; 26 block decisions, not 3, and "unsupported" in the
first seven checks; HISTOR's actual read times of profitcollector; no brackets around the URL).

This session's first write of its draft went to the name `22-…` at 15:50:29 and replaced the other session's file,
written 19 seconds earlier. The other session's text was rebuilt from its own transcript (its Write and its four
replacements) and put back at 15:52:06.

Left on my-vps, all small and created for this: `/root/crawlcheck-week-20261209` (the staging copy),
`/root/warden-lock-check-20261209`, `/root/warden-lock-check-20261202`.

## After the week: his answer, SDK 1.16.6, the lock line (9 December, evening)

Emmanuel answered the same day. "block" is his rule `mcp.tools_changed`: at connect CrawlCheck reads `tools/list`
itself, and a block means that read returned a full list whose hash differs from the baseline our SDK sent. A 502
gives `mcp.tools_unread`, which is require_confirmation. So in each of the 26 checks his read got a whole list, most
likely the 25-tool one, a second or two before our client got 502 or the 31 tools: more than one origin answers for
that host. The week's records cannot show it, because the SDK wrote only "decision is block" and our harness kept no
receipt.

He published @crawlcheck/sdk 1.16.5 (a failed `tools/list` read during connect is tried once more before it is
classified; our suggestion) and 1.16.6 (`decision_refused` carries the receipt's reason codes and what CrawlCheck
read). Both changelog entries name us.

The extension moved to 1.16.6 at 16:44 UTC: `/var/lib/crawlcheck-continuity-20261209/app-1166` on my-vps, installed in
a gVisor container; `run.sh` mounts it, `app/` (1.16.4) and `run.sh.pre-1166-20261209` are the way back. `observe.mjs`
there also writes the connect receipt into the run line (`receipt`: sha256, build id, decided_at, base_decision,
reason codes, the `mcp.*` steps), and does so when the connect fails too, so that the next block can be looked up at
CrawlCheck by hash. Test checks at 16:43 into `/root/crawlcheck-1166-test-20261209`: localstreet in enforce connected
with 15 tools and "unchanged"; profitcollector answered 502 and its `decision_refused` detail read "decision is
require_confirmation and no confirm() was given [reasons: resolve.actions.connect, policy.on_warn, mcp.tools_unread,
doubt.registry_unverified, doubt.observers_disagree; CrawlCheck could not read the tool list (http_error); decided
2026-12-09T16:43:16.618Z]".

The first timer check on it ran at 17:07 UTC: localstreet in enforce connected with 15 tools, "unchanged", receipt
`f425e6cc…ca7f`; profitcollector answered 502, its `decision_refused` carries the reasons (`mcp.tools_unread` among
them), receipt `715d69ae…2c68`.

He agreed to reciprocal lines in the two projects' lock documentation. Ours is in `warden/docs/scan.md` and its four
translations (main aa1a1df3c). Reply draft: `PromoMaterials/outreach/warm-circle-2026-11-28/24-crawlcheck-block-and-lock-line-reply.txt`.
