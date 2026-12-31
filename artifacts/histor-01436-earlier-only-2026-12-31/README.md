# HISTOR 0.14.36 on log v2: a server the previous log knew keeps its page

Live since 31 December 2026, 09:01:28 UTC, on `histor-new` (`histor-log-v2-log-1`), on the owner's word
(«уже прошол обход? выкатывай»). Source: main `4636f834c`.

## Why

A check of the public GitHub account on 30 December found that the first link of the profile README,
`https://histor.modelmarket.dev/s/236eb5f0481cc99c` ("See a recorded MCP tool change"), answered 404. The server
(AI Applyd) left the official registry on 5 November; log v2, which took the address over on 20 December, lists what
the registry lists from the switch on, so it had no row for it. The same held for 3,478 of the 78,546 servers the
previous log had pinned, 1,009 of them with recorded changes. The link is also in the main README, in the MCP security
course and the school lesson (five languages each) and behind the sample button of HISTOR's own front page.

## What went out

| Part | Where | Before | After |
|---|---|---|---|
| Log service | `histor-new`, image | `histor-log-v2:libraries-01435-20261230` (`sha256:5c526dcd…`) | `histor-log-v2:earlier-only-01436-20261231` (`sha256:12661e94823b1abeaa2412f9fc1f19f0ce9571ce2fdb50a8bdd19990f3e00cdc`) |
| Schema | PostgreSQL of log v2 | revision 29 | revision 29, unchanged |
| MOMUS | its host: the bound image | `sha256:5c526dcd…` | `sha256:12661e94…`, tagged there `histor-log-v2:earlier-only-01436-20261231` |

The image is the previous one with eleven files of main over it (`main.sha`): five Python files and six landing assets.

## Compared with main before the roll

Every file of `/app/histor` and `/app/docs/landing` in the running container (149 files) against main:
138 equal, 11 different, none missing on either side. The eleven:

- eight of this change: `histor/__init__.py`, `histor/app.py`, `histor/server_page_text.py`,
  `docs/landing/assets/desk.js`, `i18n.js` and `i18n/{es,fr,ru,zh}.js`;
- three that reached main after the roll of 30 December and had not been running, from other sessions:
  `histor/app.py` also carries `2c0ee4b79`, `819d0cd85` and `c2f8a4aea` (four sentences at the head of the descriptions
  of the two capabilities HISTOR sells, on which identifier field to fill); `histor/config.py` and `histor/crawler.py`
  carry `6b25bc50f` (comments and a docstring on when an unchanged package version is read again; no behaviour).

Not in this roll: `pyproject.toml` and `uv.lock` inside the image still name an earlier version (the running version
comes from `histor/__init__.py`); `docs/` other than `docs/landing` is not in the image by design.

## Order and times (UTC)

| Time | Step |
|---|---|
| 08:57 | The daily crawl had ended at 03:55 and a short one at 05:06; only remote reads were running. Open alerts read: none new in four hours |
| 08:58 | Payload of eleven files placed in `/root/histor-01436-earlier-only-20261231`; checksums equal `main.sha` on the host |
| 08:58:50 | `roll.sh build`: `BUILD-OK`, the files inside the image equal `main.sha` |
| 08:59:20 | `roll.sh steady`: the addresses that do not change answer as expected on the running service, loopback and public |
| 09:00:02 | The half-hourly witness push ran on the old image (see "Seen on the way") |
| 09:01:12 to 09:01:28 | `roll.sh switch`: `SWITCH-OK`, tree 943,951 to 943,973 |
| 09:02 to 09:05 | MOMUS: image copied to its host, `rebind` accepted (the vendored WARDEN is unchanged), image tagged there |

## Checks

- Running version 0.14.36; the eleven files in the container equal `main.sha`; schema revision 29.
- `GET /api/v1/servers/236eb5f0481cc99c`, loopback and public: 200, `log` = `histor.modelmarket.dev/log`, the server
  `com.aiapplyd/aiapplyd` with 20 changes, `server.thisLog` and `server.badgeText` null, `predecessor.included` true,
  every row of the timeline, the 20 changes and the 50 labels marked with that log, 40 tools.
- `/s/236eb5f0481cc99c`: 200, title "AI Applyd MCP tools and history · HISTOR", the notice in English and with
  `?lang=ru`. In a browser: the notice, one button ("Inclusion proof") that leads to the previous log and answers 200,
  a label link of the previous log 200, no feed, check or badge controls, no state chip and no "unchanged for N days",
  9 timeline rows, 20 changes, 40 tools, no console error.
- Six more servers only the previous log knew (four with changes, two without; remote and package): page and record 200,
  each marked with the previous log.
- A listed server (`a792a696e5b056eb`) answers as before and carries no `log`; an unknown id is 404 on the page and in
  the API; an unknown `?event=` of the example is 404.
- Seven minutes after the switch: healthy, no restart, 519 MiB of 4 GiB, no error line in the log, 42 remote runs
  started and 41 finished, 37 changes recorded.
- From outside the alerter shows no new alert.

## Signatures and state after the roll (owner: «проверь текущее состояние хистор подписей»)

Checked from 09:12 to 09:35 UTC, from outside, over the public addresses. Every signature was verified with the
repository's own code (`histor.checkpoint`, `histor.merkle`, `histor.logbook`, `awr`), with the keys the two issuer
documents publish and the witness keys of the two witness files on the host.

- Newest checkpoint of log v2 (size 944,352, signed 09:12:19 UTC): the log's Ed25519 signature and its ML-DSA-44
  signature verify; its root equals the signed tree head of that size.
- Newest cosigned checkpoint (size 943,916, the push of 09:00 UTC): both signatures of the log verify, and so do seven
  lines of six witnesses (CrawlCheck, IPng, Markovian, TrustFabric with an Ed25519 and an ML-DSA-44 key, Geomys,
  Mullvad). The seventh witness, `witness.gdbsecurity.com`, is missing: its 502, below.
- The log at 944,352 extends the cosigned log at 943,916: the consistency proof verifies (16 hashes).
- The newest label (leaf 944,382, 09:13:12 UTC): its `eddsa-jcs-2022` signature verifies under the log's key, and a copy
  with one second changed is refused (`AWR-PROOF-006`); the tree head of size 944,384 verifies; the inclusion proof
  verifies (14 hashes).
- The previous log, which the pages of this roll link to: a label of the example server (leaf 1,668,864 of 5,503,829,
  observed 5 November) verifies, with its tree head and inclusion proof, under the previous log's issuer. Its cosigned
  checkpoint carries valid lines of all six witnesses configured for it, cosigned at 09:15 UTC, and both signatures of
  the log.
- The daily file `histor-baseline.jsonl.gz` (created 04:40:08 UTC): the public client `histor_baseline.py` accepts its
  signature and the hash of its rows; 83,114 rows.
- The record for the web, `/web/checkpoint` (size 954, day 2026-12-31): the signature verifies under the key that
  `/web/latest.json` names.
- The service at 09:17 UTC: healthy, no restart since 09:01:28, 528 MiB of 4 GiB, no line with an error word in the
  container log; since the switch 195 remote runs started and 194 finished, none open longer than 20 minutes,
  111 changes recorded, the newest at 09:16:55; the three sandbox hosts answer with gVisor and tracing. Schema
  revision 29. The last runs of the thirteen scheduled jobs on the host (baseline, dataset export, web publish, peers,
  the previous log's witness push and the others) all ended with status 0.
- MOMUS is still bound to `sha256:12661e94…` and the image is tagged on its host; its next run is on 1 January,
  03:29 UTC.
- The witness push of 09:30:00 UTC, the first on the new image: status 0 in six seconds, "stored 8 cosignature
  line(s) at size 945014". On that checkpoint both signatures of the log verify and so do eight lines of all seven
  witnesses, `witness.gdbsecurity.com` among them; the consistency proof from the 09:00 checkpoint (943,916) verifies.
  No unit of HISTOR is in the failed state after it except the night's off-host backup.
- Certificates: `histor.modelmarket.dev` until 8 March 2027, `logs.modelmarket.dev` until 11 March 2027. The key
  files of the log, the checkpoint (Ed25519 and ML-DSA-44), the witness and the federation identity are in the
  container's data folder, and `HISTOR_PQC=1`.
- The alerter has written no new line since 03:11 UTC. Open there: the failed backup run of the night (the repair
  below) and the disks of three other hosts.

## Seen on the way, not part of this roll

- The witness push of 09:00:02 UTC, 70 seconds before the switch and on the old image, ended with status 1:
  `witness.gdbsecurity.com` answered 502 with an error page of its front proxy. The other witnesses cosigned
  ("stored 7 cosignature line(s) at size 943916"). It is that witness's daily habit, not an event of today: the host's
  journal has its 502 at the 09:00 UTC push on each of the twelve days from 20 to 31 December and at no other push
  (its other refusals since the unit's first run on 19 December: "unknown log" on that first run, and a 409 on
  26 and on 30 December). The push of 09:30 UTC reaches it every day, so one checkpoint of 48 a day lacks its line, and
  the unit shows `failed` for half an hour. The alerter does not report it. Nothing was changed.
- During the roll another session was repairing the secondary backup on the same host (a `borg extract` of the night's
  archive into `/var/tmp/histor-secondary-repair-20261231-…`, 12 GB at 08:58). The nightly off-host backup of
  31 December had failed on the secondary repository's quota (23 GB on `my-vps`); the primary archive
  `files-2026-12-31T024613Z` is complete, and the live log's dump in it was read back that morning and matched its recorded
  SHA-256. Nothing of that was touched here.
- At 09:31 UTC that repair had ended: the secondary repository lists `files-2026-12-31T024613Z` (written 09:08:57 UTC)
  beside the archives of 29 and 30 December, its quota is 28 GB and it holds 23.24 GB; the repair's folder is gone and
  the host has 51 GB free. Still as the night left them: `last-run.json` says `ok: false`, the unit
  `histor-offhost-backup.service` is `failed` and the alerter's line stays open until the next run, 1 January
  about 02:00 UTC. `my-vps`, which holds the secondary, has 8.1 GB free (90 %).

## Rollback

`/root/histor-01436-earlier-only-20261231/roll.sh rollback` on the host: the previous image and the saved `.env`.
No table changed, so nothing else has to be undone. Then rebind MOMUS (`scripts/ops/histor-momus/rebind.sh`).

## Not done

- PyPI and the MCP registry still carry earlier versions. `scripts/release-notes/v0.14.36/histor.md` is ready; the
  colleague task §260, step 5, waits for the owner's word on releasing 0.14.36 in place of 0.14.35.
- The GitHub mirror of `histor` is not synced.
