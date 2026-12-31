# HISTOR 0.14.28: the baseline names the other observers that read the same set · 24 December 2026 UTC

Owner: «Да, добавь» (to "add the number of independent observers to the baseline file").

## Why

A client that meets a list other than HISTOR's cannot tell a server that changed from one that treats this client
apart. HISTOR is one reader. Three observers run by other people publish the digest of every list they read, in the
same format, and the daily cross-check already stores those files whole under `/datasets/peers/`.

## What changed

- `histor/histor/baseline.py`: `observed_by_others` reads the cross-check's newest files (`HISTOR_PEERS_DIR`). A row
  gets `observers` (whose newest reading of the endpoint, at most seven days old, is the row's set) and
  `observersOther` (`{slug: digest}` of those whose newest reading since `unchangedSince` is another set). The signed
  header lists the observers with the files used and their SHA-256. A missing or broken file leaves its observer out.
- `histor/deploy/baseline.sh`: mounts `/var/lib/histor-datasets/peers` read-only into the job's container.
- `histor/clients/python/histor_baseline.py`: `check()` answers `observers`, those who got the very list the caller
  got; the command line counts them. `match` values are unchanged.
- `histor/deploy/baseline-page/index.html`, `docs/api.md`, `CHANGELOG.md`.
- `histor/histor/dataset_index.py`: main was ahead of production here (the link to the monthly report), so the roll
  takes it along, with the file's size corrected.
- Left out: heldfast (its fingerprints are per tool, in another format, and each day covers a part) and ScraperWatch
  (a change log, no digest). WARDEN's reader ignores the new members.

## Trial before any switch

`trial.sh`: the new image on the production database, read-only, into the kit's folder. 71,984 rows, 8.8 MB, 69 s
inside 1 GiB. Of 36,906 remote servers:

| Other observers with the same set | Servers |
|---|---:|
| 3 | 190 |
| 2 | 30,247 |
| 1 | 2,061 |
| 0 | 4,408 |

240 rows carry `observersOther`; in 148 of them two observers agree with each other on the other set. No package has
an observer: the three read remote servers only. The same count on the file of 07:47 UTC gave 94 % with at least one,
against 88 % at 14:04: 2,429 sets changed in between (1,853 on gateway.pipeworx.io), after the others had read them.

## Checks

- HISTOR's whole suite on SQLite and PostgreSQL, in four parallel parts: 2,405 passed, 9 skipped, 1 failed
  (`test_toolcost_modern`, a time budget, on a machine with a load average above 90). Run alone it passed.
- The new client against the trial file: Context7, Hugging Face, Exa and Microsoft Learn `same`, read by two other
  observers; DeepWiki `same` with none (the others do not list it); 8d-problem-solving.com `different` from HISTOR's
  reading of 14 December, and two other observers got the list the client got.

## Rollout

Kit: `v2.sh build | switch | rollback`, on `01427-20261224` (`c44bee9f…`). Every running Python file was compared with
main first; only `dataset_index.py` differed.

| Step | UTC | Result |
|---|---|---|
| build | 24 Dec 14:03 | `histor-log-v2:01428-20261224` `2861566d…` on histor-new, kit `/root/histor-01428-observers-20261224` |
| switch | 24 Dec 14:09 | health 0.14.28, checkpoint 415,180 kept and growing after; `/mcp-statistics` 0.05 s. Two to three minutes earlier another session had raised the database's `wal_sender_timeout`; its `compose.yml` was left as it is |
| page, client, job | 24 Dec 14:09 | installed, equal to main; the previous ones in the kit's `before/` |
| file | 24 Dec 14:11 | `histor-baseline.service` run by hand: 71,984 rows, 8.8 MB, read back by the published client |
| data index | 24 Dec 14:14 | `/usr/local/lib/histor-dataset/dataset_index.py` from main, page rebuilt ("9 MB") |
| cross-check override | 24 Dec 14:15 | drop-in `70-runner-module.conf` of 22 December moved to `before/`: the image carries the 64 MB limit |
| MOMUS | 24 Dec 14:15 | bound to `2861566d…`, read back from `live-image.json` (another session ran the rebind at the same time and got there first) |

Read as a stranger from the public site: Context7 `same … read by 2 other observers too`; 8d-problem-solving.com
`different … 2 other observers got the same as you`; the four observer files named in the header have the SHA-256 it
says. The page has no sideways scroll at 375 px.

The way back: `./v2.sh rollback` and the MOMUS rebind, the files from `before/`, then
`systemctl start histor-baseline.service`. The image of 0.14.27 ignores `HISTOR_PEERS_DIR`, so the new job script
works with it too, and the new client answers an empty `observers` for its file.
