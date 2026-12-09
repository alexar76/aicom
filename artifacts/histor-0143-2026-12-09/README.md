# HISTOR 0.14.3 in production (2026-12-09)

Owner, 2026-12-09: «Правка HISTOR - делай», «давай корректно решим этот вопрос» (the seventh witness), «ну как все
сделаешь и проверишь выкладывай хистор на прод». All times UTC.

Switched at 05:37:11–05:37:28 on the HISTOR host (151.243.171.216), three minutes after the nightly crawl (run 561007,
2026-12-08 19:23:40 to 05:34:12) had finished. `switch_when_idle.sh` waited on the host from 05:32:47 and ran
`histor.sh switch` at the first moment with no unfinished run.

| | image |
|---|---|
| live | `histor-histor:0143-20261209`, `sha256:d66f289bec61…` |
| rollback | `histor-histor:pre-0143-20261209` = the previous production image `sha256:6885e25aec18…`, `/root/histor-0143-20261209/histor.sh rollback` on the host |

The image is the production image with three files of main overlaid: `app.py` (8f0499e50), `cosign_cli.py` and
`__init__.py` (050baabc7). Before the build all 79 `.py` files of the package in the running container were compared
with main: those three were the only ones that differed, and nothing had been changed inside the container
(`docker diff`). After the switch production equals main for the `histor/` package.

## What changed

- **A proof that needs a tree node the log does not hold answers 410**, "this proof needs a tree node the log no
  longer holds", where it answered 500. It concerns the 146 labels at positions 4,418,560 to 4,418,705 and consistency
  proofs from a size inside 4,418,561 to 4,419,347 (`../histor-host-move-2026-12-08/`).
- **A witness can be paused in the witnesses file.** `"paused": "<why>"` keeps the entry in the file and out of the
  runs; each run prints the reason and does not fail for it. witness.gdbsecurity.com is paused in
  `histor/deploy/witnesses.staging.json`, installed as `/etc/histor/witnesses.json` on the host (the previous file is
  kept as `witnesses.json.before-paused-20261209`): it holds size 4,458,015 of the history the log abandoned on
  2026-12-08. Remove the line when its operator has reset it (mail sent by the owner on 2026-12-09).

## Checks

- `histor.sh switch`, on the host: health ok on PostgreSQL, version 0.14.3; inclusion proof for leaf 4,418,600 → 410;
  inclusion proof for leaf 4,419,348 and the consistency proof from 4,419,348 → 200; "checks passed at tree size
  4491652", restarts 0.
- From another host (factory-vps), 05:40: `/health` reports 0.14.3; the inclusion proof for leaf 4,418,600 and the
  consistency proof from 4,418,706 answer 410 with the reason; the inclusion proof for leaf 4,419,348 and the
  consistency proof from 4,419,348 answer 200; `/`, `/log`, `/changes`, `/api/v1/declared` answer 200.
- Witness push at 05:47 with the new file: exit 0, "witness.gdbsecurity.com: paused in the witnesses file (…); not
  asked", seven cosignature lines of six witnesses stored at size 4,491,779. `histor-witness-push.service` is no
  longer in the host's failed units.

## The same morning: SKOPOS

The new host had no SKOPOS agent. It is now enrolled as `histor-vps`, the name that stands for the host serving
histor.modelmarket.dev; the host HISTOR left reports as `histor-old` (a new entry in SKOPOS's `servers.yaml`, the
previous file kept beside it); the old credential of `histor-vps` is revoked. The alerter's expected hosts gained
`histor-old` (main 4a93dd548); its checks for both names are green.

## MOMUS

- The image went to the MOMUS host as a file with resume (`rsync --partial`, four attempts from the HISTOR host to the
  Mac, then to the MOMUS host) and was tagged there, `histor-histor:prod-d66f289b-20261209`: an untagged image is
  removed by that host's hourly cleanup, and the daily run extracts WARDEN from it.
- `scripts/ops/histor-momus/rebind.sh` at 05:57: bound `sha256:6885e25aec18…` → `sha256:d66f289bec61…` (rebound; the
  vendored WARDEN is unchanged).
- One run started by hand right after: run `20261209T055751`, status passed, image `sha256:d66f289bec61…`, live
  sandbox check 3 of 3.

## Later the same day

- **Backup status page.** `backup_status_published[histor.modelmarket.dev]` had been open since the move. The receiver
  on the old host holds no repository (empty since 2026-11-25); what the alerter read at
  `https://histor.modelmarket.dev/.aicom/backup-status.json` was the report of HISTOR's own nightly off-host backup,
  and that backup now runs on the new host. `receiver_status.py`, the two `aicom-backup-status` units (the text in
  `deploy/backup/receiver.sh`) and `deploy/backup/histor-status-own-run.conf` are installed there; the page is
  rewritten every 10 minutes and answers the alert host only (403 to others). The alert closed at 06:39; the alerter
  is at 159 of 161 with two disk alerts open (admin-vps, pingblip). Nothing was moved from or removed on the old host.
- **A paused witness comes back by itself** (main d1c7156b1). As built, the pause would have needed a hand: the
  witness is not asked, and its cosignature reaches the log only in the answer to a push.
  `histor/deploy/witness_resume.sh`, installed as `/usr/local/sbin/histor-witness-resume` with a daily timer
  (09:40), asks each paused witness once with the same `witness-submit` command; a real cosignature removes the
  `paused` line on the host and sends the operator one message; a refusal changes nothing.
- **What witness.gdbsecurity.com answers now.** The first run of that probe, 11:35: `403: log previously forked;
  cosigning is permanently withheld pending human review`. Until the evening of 8 December it answered 422. Its
  operator has to review it by hand; the mail of 9 December gives the account and the offer of the tree heads of both
  histories.

## Not done

- witness.gdbsecurity.com stays paused until its operator has reviewed the fork.
- The public note on the log's page about the 642 positions and the 146 labels.
- `server.json` now says 0.14.3; the registry and PyPI still carry what they had (publishing is the colleague's step).
