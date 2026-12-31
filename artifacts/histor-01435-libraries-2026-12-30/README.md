# HISTOR 0.14.35 on log v2, with the sandbox observer and the author kit

Live since 30 December 2026, 09:02 UTC, on `histor-new` (`histor-log-v2-log-1`), on the owner's word («Выкатывай»).
Source: main `ec0a3de85`.

## What went out

| Part | Where | Before | After |
|---|---|---|---|
| Log service | `histor-new`, image | `histor-log-v2:delivery-01434-20261229` (`sha256:2731910a…`) | `histor-log-v2:libraries-01435-20261230` (`sha256:5c526dcd…`) |
| Schema | PostgreSQL of log v2 | revision 28 | revision 29: `changes.libraries` |
| Sandbox observer | `competing-lab`, `pingblip`, `my-vps`: `/usr/local/bin/histor-observe` | `78402ebf…` | `7c635879f63f7b2492b1a649280632ffa5a471ab18d2b3b50e7ca9a5198e8645` |
| MOMUS | its host: `observerSha256` and the bound image | `78402ebf…`, `sha256:2731910a…` | `7c635879…`, `sha256:5c526dcd…` |
| Author kit | `/var/www/histor-ci-kit/mcp-same-version-ci-v1.zip`, nginx snippet, `/integrations` | 404 | 200, `c9b4511999e181cb…` |
| Lists of datasets | `/var/www/histor/llms.txt`, `/usr/local/lib/histor-dataset/dataset_index.py`, `/datasets/` | two study datasets not linked | linked |

The image is the previous one with sixteen files of main over it (`main.sha`): ten Python files, the integrations
page and five landing assets. It also drops fifteen AppleDouble files (`._*`) that earlier kits had copied in.

## Compared with main before the roll

- Image: 685 files equal to main; the ten Python files equal to main as it was before 0.14.35 (`c28350a52`);
  the integrations page and four assets older than main, served by the nginx override instead.
- Observer: `78402ebf…` on all three hosts, equal to main before 0.14.35.
- nginx snippet, integrations override, `dataset.py`: equal to main before 0.14.35.
- `llms.txt` and `dataset_index.py` on the host lacked one more line of main: the link to `/datasets/malware/`
  (main `a7e4cefb1`, 26 December, another session's work; the page itself has been live since then). It went out
  with this roll.
- Not in this roll: `pyproject.toml` and `uv.lock` inside the image still name an earlier version (the running
  version comes from `histor/__init__.py`); `docs/` other than `docs/landing` is not in the image by design.

## Order and times (UTC)

| Time | Step |
|---|---|
| 09:00:50 | First switch. The new image started, applied revision 29 and passed the version, file, schema and local checks. The script then asked `https://histor.modelmarket.dev/log/v2/checkpoint`, which does not exist (that host serves the previous log under `/log/`; log v2 answers on `logs.modelmarket.dev`), got 404 and restored the previous image and revision 28. A fault of the check, not of the image. Two restarts, back at 09:01:04 |
| 09:02:00 | Second switch with the address corrected: `SWITCH-OK`, tree 855,534 to 855,548 |
| 09:02:24 to 09:03:12 | `my-vps`: two real packages observed with the new file before it replaced the installed one, then installed |
| 09:04:26, 09:05:55 | `competing-lab`, `pingblip`: the same |
| 09:06 | MOMUS: pin set (copy `config.json.pre-observer-78402ebf-20261230`), image rebound |
| 09:08:05 to 09:10:32 | MOMUS run `20261230T090805`: passed |
| 09:08:37 | Kit, integrations page, `llms.txt`, datasets-page script installed; nginx tested and reloaded; `/datasets/` rebuilt |

## Checks

- Running version 0.14.35; the sixteen files in the container equal `main.sha`; revision 29; `changes.libraries` exists.
- `/api/v1/changes/{id}` of the newest change carries the `libraries` member, on the loopback and the public address.
- Seven minutes after the switch: 53 changes recorded, 76 remote runs started and 75 finished, no run left
  unfinished from before, no error line in the log, 482 MiB of 4 GiB.
- Observer try on each host, as the service user, before the swap:
  `pypi:mcp-server-time` 2026.12.25, 3 tools, `mcp` 2.4.1, `mcp-types` 2.4.1, `pydantic` 2.14.4, `pydantic-core` 2.50.5;
  `npm:@upstash/context7-mcp` 4.9.21, 2 tools, `@modelcontextprotocol/core` 2.4.0, `@modelcontextprotocol/server` 2.4.0,
  `zod` 4.6.7. The same on all three hosts.
- `python -m histor sandboxes` from the new container: hosts 1, 2, 3 ok, observer 5, gVisor, trace, observation network.
- MOMUS run `20261230T090805`: status passed; behaviour 72 of 72 executed, none missed, no false positives, none
  incomplete, with `observerSha256` `7c635879…` and image `sha256:5c526dcd…`.
- Newest checkpoint after the switch (size 855,803): the log's Ed25519 and ML-DSA-44 lines verify with HISTOR's own code.
- From outside: the kit ZIP 200 with the checksum of main, its demo runs after download; `/integrations` has the section
  and the link; `/llms.txt` and `/datasets/` list both study datasets. `/datasets/` differs from the earlier page by
  three added lines only.
- Alerter after the switch: 160 of 163, the same three disk alerts as before.

- Witnesses: the witnessed checkpoint read at 09:10 UTC is of the 09:00 round, before the switch (size 855,482):
  six witnesses, all six lines verify, an edited root does not.
- The 09:30 UTC round, the first one run by the new image: the job ended with success in five seconds and stored 8
  cosignature lines at size 856,613. All seven configured witnesses are there (one of them answered at the second
  ask, as the job's log says); their seven lines verify with HISTOR's own code under the configured keys, as do the
  log's Ed25519 and ML-DSA-44 lines, and an edited root does not verify. The eighth line is a second one of the
  Google staging witness under a key that is not in the configured list; this check does not cover it.

## What is not visible yet

- No stored package change has the same version on both sides, so the server-page sentence about an unchanged
  version and moved libraries shows on no page yet. Counted on 30 December: 38,382 good package readings in this
  log, each of a different version; 2,071 package changes, none within one version.
- Corrected the same day: the first text here said HISTOR did not install a package again at an unchanged version.
  By its rules it does, when the behaviour record of the good run is incomplete, and that is 31,086 of 34,311 good
  package pages (a skipped call is enough). They wait in a rotation behind never-read packages, and since this log
  started on 20 December that queue has taken all the room (19,915, 14,823, 8,409 left at the last three crawls).
  About two crawls from now it is empty, and some 6,400 places a night go to the rotation: fresh installs of
  unchanged versions, without any new setting.
- The repeat setting (`HISTOR_PACKAGE_REPEAT_DAYS`, `HISTOR_PACKAGE_REPEAT_PER_CRAWL`) covers the other 3,225
  pages, whose record is complete and which nothing else reads again. It was 0 and 0 at the roll and is on since
  12:00 UTC the same day (next section).
- After the roll, `crawler.py` and `config.py` in main differ from the running image by this correction in a
  docstring and a comment. No behaviour differs; it goes out with the next roll.
- `launch.libraries` appears on package runs from the next daily crawl (about 16:45 UTC). To look at on 31 December.
- PyPI has `aimarket-histor` 0.14.33; the package release is a separate step.

## Repeat installs switched on, 12:00 UTC

On the owner's word («включай»), after the explanation above: 30 days, at most 150 packages a crawl.

- The compose file of the running log (`artifacts/histor-v2-takeover-2026-12-20/compose.switch.yml`, main
  `2490f4fed`) gained `HISTOR_PACKAGE_REPEAT_DAYS: "30"` and `HISTOR_PACKAGE_REPEAT_PER_CRAWL: "150"`; the file on
  the host was equal to the copy in main before and is equal to it now (`ca149a68…`).
- `repeat.sh apply` on the host, after the 12:00 UTC witness round: the log service restarted once and has run
  since 12:00:40 UTC on the same image (`sha256:5c526dcd…`); the database container was not touched.
- Checked: the service reads 30 and 150; version 0.14.35, revision 29; tree 864,491 to 864,528; the newest
  checkpoint (864,528) carries both valid lines of the log; the witnessed one of the 12:00 round (864,491) has all
  seven witnesses; 9 changes and 4 remote runs in the first 80 seconds, no error line; MOMUS still bound to the same
  image, nothing to rebind; public pages answer.
- What it does and when: all good readings in this log are younger than ten days, so nothing is due for a repeat
  before about 19 January 2027. From then a crawl installs afresh up to 150 packages with a complete record, oldest
  good run first, inside the same cap of 8,000 runs a crawl. The crawl's statistics name them as `repeated` and
  `repeatable`.
- Off again: `bash /root/histor-libraries-01435-20261230/repeat.sh rollback` on `histor-new` (one restart), and the
  two lines out of the compose file in main.

## Rollback

1. Log: `bash /root/histor-libraries-01435-20261230/roll.sh rollback` on `histor-new`. It stops the service, saves
   what `changes.libraries` holds to `libraries-at-rollback.tsv`, drops the column and revision 29, and starts the
   previous image. Then rebind MOMUS (`scripts/ops/histor-momus/rebind.sh`).
2. Observer, on each sandbox host: `bash /root/histor-observer-01435-20261230/observer.sh rollback`
   (the earlier file is `/usr/local/bin/histor-observe.before-libraries-20261230`). Then the MOMUS pin back from
   `config.json.pre-observer-78402ebf-20261230` and one `momus-quality.service` run.
3. Host files: the earlier copies are in `/root/histor-libraries-01435-20261230/host-before/` on `histor-new`.

## Left on the hosts by this roll

- `histor-new`: `/root/histor-libraries-01435-20261230/` (kit, logs, earlier host files), the new image; the previous
  image and its kit `/root/histor-delivery-01434-20261229/` are untouched.
- Sandbox hosts: `/root/histor-observer-01435-20261230/`, `/usr/local/bin/histor-observe.before-libraries-20261230`.
- MOMUS host: `/etc/momus-quality/config.json.pre-observer-78402ebf-20261230`, the new image loaded by the rebind.
