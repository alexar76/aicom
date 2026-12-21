# Log v2 takes over from the original log: preparation · 20 December 2026 UTC

The owner said «Yes, switch today», then «переключай если уже можно». The witness side was ready: Witness Network
listed v2 on 18 December, and all seven witnesses cosign it (GDB Security since 01:21 UTC on 20 December). The switch
was held anyway, before anything irreversible. The successor leaf freezes the original log for good, and only the
crawler appends to it (`crawler.py`, the one `logbook.append` caller besides `lineage.py`). From that leaf on, all
collection has to happen in v2, and v2 could not carry it yet.

The owner then said «Yes, prepare v2», and decided:
1. histor.modelmarket.dev stays the product address and moves to v2.
2. Server pages start fresh in v2.
3. ML-DSA on v2 comes later.

Then: «делай все чтобы мы были готовы». This file records what is ready, and the order for switch day: `switch.sh`.

## Switched · 20 December 2026, 16:17–16:37 UTC

The owner moved the switch from the next morning to the same evening: «ну ок … делай». That keeps the daily crawl in
its evening-to-night window, and the first crawl of v2 ran while it could be watched. Record: `switch-record/`
(`switch.log`, both leaves, the final cosigned note, the witness keys used).

| UTC | Step | Result |
|---|---|---|
| 16:17 | preflight | passed (original 5,503,785, v2 58) |
| 16:23 | freeze | the original log held at 5,503,828 (crawl and remote polling off, same image `4b3afaeb…`) |
| 16:24 | successor | leaf 5,503,828 names logs.modelmarket.dev/log/v2; **final head 5,503,829**; meta `lineage_successor` set; the log appends nothing more |
| 16:32 | final | 5,503,829 cosigned by all six witnesses of the original log (crawlcheck, krabbel, markovian, Google ×2 lines, geomys, stagemole) |
| 16:32 | predecessor | v2 leaf 58 (tree 59) names the final head with six verified cosigners |
| 16:32 | takeover | v2 on 0.14.17 (`b37ebfd6…`), checkpoint 59 → 59, WAL slot keep 8GB, standby streaming; the crawl started on its own |
| 16:33 | nginx | eleven routes answered from the right instance |
| 16:33 | timers | export, peers and the runtime record follow v2 |
| 16:35 | MOMUS | rebound to `b37ebfd6…`; the daily run started by hand passed (run 20261220T163618) |

Changed during the switch:

- **v2's WAL slot keep went from 2GB to 8GB**, like the original log. The original writes about 6 GB of WAL a day
  on average (512 GB since 23 September), and the first crawl writes a lot at once. A slot lost behind a short
  tunnel break would stop signing, as on 11–13 December.
- **MOMUS's runtime adapter** (`/opt/momus-quality/histor_runtime.py` on admin-vps, now in
  `momus/deploy/histor_runtime.py`) accepted only `histor-histor-1` in the runtime record. The first rebind refused
  with `RuntimeUnavailable`. It now accepts the two log containers. The sandbox credentials still come from the
  stopped copy named `histor-histor-1` on admin-vps.

- **HISTOR's identity in the federation was kept** (16:44–16:47 UTC). At 16:34 hub.modelmarket.dev and
  hunt.modelmarket.dev marked HISTOR `key_mismatch`: v2 had its own `provider.key`, the federation signing key,
  which is separate from the log's issuer key (`histor/signing.py`). They kept serving their last-indexed HISTOR
  catalogue, fail-closed, and the alerter's `hub_federation_pins_accepted` failed for both. The log needed a new key
  because of the fork; the provider did not. v2 now holds the original instance's `provider.key` and
  `provider.key_mldsa`; its own key is kept in the kit as `v2-provider.key.own-20261220`. The staging had also left
  `HISTOR_PQC=0`, under the wrong belief that it was the checkpoint ML-DSA of decision 3. It is the hybrid federation
  signing that hubs with `AIMARKET_PQC_REQUIRE` need, so it is now `1` in the live compose and in
  `compose.switch.yml`. Both instances' `/.well-known/ai-market.json` now show the same Ed25519 and ML-DSA public
  keys. Each change recreated v2, which interrupted its first crawl.

At 17:00 UTC v2's witness push went 58 → 28,865 with consistency proofs, and all seven witnesses cosigned (GDB Security
had already read 27,725 by itself). The original log's push holds its witnesses at 5,503,829. hub and hunt show HISTOR
`active` again (re-crawled 16:50–16:51 UTC); the alerter is back to the four disks. The first crawl runs again after
the recreates.

At 16:37 UTC: v2 at 4,040 (remote polling labelling), registry harvest at 71,000 servers, WAL lag 0, the log at
389 MiB of 3 GiB.

## vet402 lookups · 20 December 2026, evening (owner: «разберись с vet402»)

Both instances logged `delivery links: vet402 lookup failed for 3 route(s)` every five minutes. vet402 now answers
`402` with `error: keyless_daily_limit`: 100 free key-less checks per IP and UTC day, counted together with decision
calls. After that it charges 0.002 USDC a check, or 49 USDC for 30 days of Pro, and a free API key is not under the cap. From the Mac
(another IP) the same check answered 200. HISTOR spent the allowance itself:
- it refreshed hourly (3 routes, 72 a day);
- after any failure it asked again every five minutes (36 an hour);
- since the switch there were two instances on one IP, and the frozen original's pages are no longer served at all.

The change rows of `POST /x402/histor-check` and `/x402/warden-scan` lost their vet402 delivery links. On v2 they were
never filled after its restarts.

HISTOR 0.14.18 (`roll-01418.sh`, image `histor-histor:01418-20261220`):
- it refreshes every six hours;
- the first `402`/`429` stops the round, keeps the last records, and waits for the next UTC day (00:05);
- `HISTOR_DELIVERY_LINKS=0` stops lookups, and the original instance sets it;
- `HISTOR_VET402_API_KEY` is sent as a bearer token. A free vet402 key needs an account, which is the owner's call;
  without it, v2 uses about 12 of the 100 a day.

Rolled at 17:14 UTC:
- v2 is on 0.14.18, checkpoint 46,289 → 47,534. Its one lookup got the `402` and paused until 2026-12-21 00:05 UTC.
- The original is on 0.14.18 with `HISTOR_DELIVERY_LINKS=0`. It is still frozen at 5,503,829 with `lineage_successor`
  in place, and its witness still answers.
- MOMUS is rebound to `6853045a…`. The v2 restart interrupted its first crawl a third time.

## Change links · 20 December 2026, 19:25–19:28 UTC (owner: «Исправление в два шага - делай»)

Found while checking which outside readers depend on the log: `GET /api/v1/changes/{id}` (the change diff behind
each "diff" button, security events and money changes) answered `200` 3,452 times before the switch and `404` 418 times
after it, and `/log/api/v1/changes/{id}` did not exist. Change ids are per database: the original numbered its
changes 1..436,980; v2 had none yet and would have started at 1, so old links would soon have opened a different
change of v2, and feed entry ids (`…/changes/{id}`) would have repeated.

1. v2's sequence `public.changes_id_seq` set to 999,999 (`is_called`), inside a transaction that locked `changes` and
   refused if v2 had any change. v2's first change gets id 1,000,000. The original is frozen, so its range stays
   1..436,980.
2. nginx (`nginx-histor.switch`, installed live; previous file
   `/root/histor.modelmarket.dev.nginx.before-change-ids-20261220`): `GET /api/v1/changes/{1–6 digits}(/cost)` goes to
   the original instance; seven digits and more go to v2. `/log/api/v1/changes/{id}(/cost)` added to the original
   log's read-only routes.

Checked live: `/api/v1/changes/65074`, `/65074/cost`, `/1`, `/436980` and `/log/api/v1/changes/65074` answer `200`
with the original's data; `/436981` and `/1000000` answer `404` (v2 has no change yet); `POST` is refused (`403`);
`/`, `/health`, `/api/v1/stats`, `/checkpoint`, `/log/checkpoint` answer `200`.

For the next successor log: set the new log's id sequences above the old log's before it records anything.

## Open-data snapshots · 20 December 2026, evening (owner: «да!» to a final snapshot of the original log)

Every HISTOR job was checked after the switch (owner: «посмотри у нас все задачи связанные с хистором перенастроены»).
On v2: histor-peers, histor-runtime-publish, histor-export-dataset (drop-in `log-v2.conf`), histor-log-v2-backup,
histor-log-v2-witness-push, the off-host backup (both logs), MOMUS. On the original, on purpose: histor-witness-push,
histor-witness-resume, histor-peer-log-witness@canari, histor-backup. Through the public address, so on v2 by
themselves: money-changes (its cursor 436,972 keeps working because v2's change ids start at 1,000,000), IndexNow,
cite-index, the Zenodo reminder. `skopos-warden-quality` on admin-vps defines `LIVE_CONTAINER = 'histor-histor-1'`
but never uses it.

The weekly snapshot (`histor-export-dataset`, uploaded to Hugging Face by `histor-upload-hf`) would have been taken
from v2 on 21 Dec after its first crawl: v2 holds no change yet, so `changes.jsonl.gz` would have been nearly empty
(the 14 Dec snapshot: 436,980 changes, 9.8 GB, of which toolsets 9.7 GB), and Hugging Face's main branch would have
shown it.

- `histor.dataset`: a log with a histor-tlog/2 lineage writes it into the signed manifest (`lineage.successor` /
  `lineage.predecessor`: origin, leaf index, id; the predecessor's final snapshot from
  `HISTOR_DATASET_PREDECESSOR_SNAPSHOT`) and the card says so: "The final snapshot of this log" for the frozen
  original, "History before this log" with the link for v2. Without a lineage nothing changes. Test added.
- `export_dataset.sh`: `HISTOR_DATASET_MODULE_FORCE=1` mounts the host's `dataset.py` even when the image has one,
  so the fix reaches the export without recreating v2 (that would interrupt its first crawl);
  `HISTOR_DATASET_PREDECESSOR_SNAPSHOT` is passed to the export container.
- Host: both files installed (previous copies `*.before-lineage-20261220`); drop-in
  `histor-export-dataset.service.d/lineage.conf` sets both variables for v2's export, the link being
  https://histor.modelmarket.dev/datasets/2026-12-20/ (nginx sends a dated snapshot no longer kept on the host to its
  Hugging Face tag).
- The original log's final snapshot: `systemd-run --unit histor-export-final-20261220
  --setenv=HISTOR_DATASET_MODULE_FORCE=1 /usr/local/sbin/histor-export-dataset --now` (the script's defaults are
  the original instance), started 19:47 UTC; it uploads to Hugging Face as `snapshot-2026-12-20`.

## ML-DSA on v2 · 21 December 2026, 03:58 UTC (owner: «ML-DSA после обхода», then «Включай ML-DSA»)

v2's first crawl finished at 02:39:46 UTC (run 37: 8,000 packages attempted over four runs since 16:33). The first v2
open-data snapshot followed at 02:41 (200 MB, `snapshot-2026-12-21`, 548 changes with ids from 1,000,000, its card
linking the original's final snapshot); the original's final snapshot had finished at 21:12 UTC on 20 December (11 GB,
436,980 changes, Hugging Face `snapshot-2026-12-20`). Last night's off-host backup (02:08–02:52 UTC) carried both logs
(`pg_dumps: 2`, `log_v2`).

- `/opt/histor-log-v2/compose.yml`: `HISTOR_CHECKPOINT_MLDSA44: "1"` beside `HISTOR_PQC` (previous copy in
  `switch-20261220/compose.yml.before-mldsa-<stamp>`), same in `compose.switch.yml`; the log container recreated
  (same image `6853045a…`), healthy in seconds. No crawl was running.
- HISTOR made `checkpoint-mldsa44.key` on the data bind; meta `checkpoint_mldsa44_from_size` 119,579, key id
  `73691f25`; `/api/v1/issuer` lists `checkpoint.mldsa44.vkey` and `fromTreeSize` 119,579. The published checkpoint at
  119,582 carries two lines of `logs.modelmarket.dev/log/v2` (Ed25519 and ML-DSA-44, type 0x06).
- 04:00 UTC push: all seven witnesses (eight lines) cosigned 119,594, a head with both log lines.
- `histor.witnessed@v1`'s `check_note` (hestia-agents, run locally on that cosigned note) verifies it with seven
  witnesses; the extra log line is ignored as signed-note says.
- Backup: `histor-log-v2-backup` started by hand at 03:58 UTC; `keys-20261221T035821Z.tar` holds
  `data/checkpoint-mldsa44.key`. A start without that file is refused from now on, so it must stay in every backup;
  the off-host run tonight takes the whole bind.
- MOMUS: `rebind.sh` with `HISTOR_CONTAINER=histor-log-v2-log-1` → "already bound" (image unchanged).

## Error sweep · 21 December 2026, 04:40–05:30 UTC (owner: «проверь внимательно есть ли еще ошибки»)

Every URL pattern that answered 200 at least three times before 16:37 UTC on 20 Dec was compared with how it answers
after (nginx access logs of 20–21 Dec), and every table's rows were compared between the two databases. Found and
fixed, all live and checked on the public site:

1. **`/log` redirect loop.** nginx answered `/log` with 301 → `/log/` (a prefix location with proxy_pass) and the
   original instance sends `/log/` back to `/log` with 307: every direct visit, bookmark and crawler since the switch.
   `location = /log` now goes to v2's own page (200; `/log/` → `/log`).
2. **Confirmation-hint event numbers** (`extras_changes.seq`, the `event=` of
   `/s/<id>?approval_relaxing=true&event=N` and of `/api/v1/servers/<id>?…`): per database, like change ids.
   175 × 404 after the switch against 8 before (Baidu, Semrush, people). v2 already had 237 events numbered 1–237.
   With the owner's «перенумеровывай»: v2's 237 rows moved to 1,000,000–1,000,236 inside one locked transaction, and
   `extras_changes_seq_seq` continues from there (the seq is in no signed entry; only links and feeds use it). nginx:
   `map "$arg_approval_relaxing|$arg_event"` sends 1–6-digit events on `/s/<hex>` and `/api/v1/servers/<hex>` to the
   original. Checked: events 443407 and 383347 open with the original's record.
3. **Old cursors.** `/changes?…&before=N` and `/api/v1/changes?…&before=N` with N ≤ 6 digits (a page reached before
   the switch) now continue in the original log instead of an empty v2 page; v2's own seven-digit cursors stay on v2.
4. **Server cards.** v2 has read 30,000 of the original's 72,765 cards (3,000 a round); `/api/v1/servers/<hex>/card`
   that v2 answers 404 is taken from the original, like labels.

`security_events.seq` is per database too (the original to 897,667). Nobody reads `/api/v1/security-events` (no request
in four days of logs, no consumer in the repository), but a reader with an old cursor would have seen nothing until v2
passed 897,667. With the owner's «да» (05:4x UTC): v2's 9,405 events moved to 1,000,000–1,009,404 in one locked
transaction, the sequence continues from there; `webhook_cursors` is empty. Checked: `after=897667` returns v2's events
from cursor 1,000,000. Watch subscriptions, payments, webhook cursors,
client reports: none in either database. Classifier verdicts (4,200 in the original, 0 in v2): the classifier has no
API key on either instance, so nothing new is made; the old verdicts stay in the original's final snapshot. Signed
revisions (8 in the original): v2 reads the same publisher indexes (`HISTOR_REVISION_SOURCES`). Settings present
only in the original's container all equal the code defaults, except the receipts issuers and the witness logs,
which stay with the original instance by design. `/ai-market/v2/health` and `/mcp` answered 404 before the switch
too. `/.well-known/aicom-histor-runtime.json` is 403 outside admin-vps by design.

Previous nginx files: `/root/histor.modelmarket.dev.nginx.before-{log-exact,events,cursor-card}-20261221`.

## State found (14:30 UTC)

| | Original log | Log v2 |
|---|---|---|
| Container | `histor-histor-1`, 127.0.0.1:9490 | `histor-log-v2-log-1`, 127.0.0.1:9491 |
| Origin | `histor.modelmarket.dev/log` (vkey `…+ad3ca066+…`) | `logs.modelmarket.dev/log/v2` (vkey `…+029c1018+…`) |
| Issuer (labels and checkpoints, one Ed25519 key) | `did:key:z6Mkw1CV…xR9` | `did:key:z6Mko1qr…Vc3u` |
| HISTOR | 0.14.16 | 0.14.16 |
| Vendored WARDEN | 0.43.5 | **0.39.0** (image chain from an older base) |
| Tree | 5,500,850 and growing | 58 |
| Crawl, remote polling | on | off |
| Sandboxes, classifier, revisions, subregistry | on | not configured |
| Public surface | the whole site and API at histor.modelmarket.dev | checkpoint and tiles only, at logs.modelmarket.dev |
| PostgreSQL | 45 GB, 1536 MiB limit | 512 MiB limit; `targets` 138,941 and `remote_schedule` 70,849 from its own registry sync |
| Off-host backup | daily, borg | **not covered** (only its WAL standby and the standby's key copies) |

Server ids are derived from the server, and they are the same in both logs (checked: `7c3248da987439aa` is
`io.github.alexar76/histor` in both).

## What is ready

### Live now: no effect on the original log

1. **v2 runs the main log's image** (`v2-image.sh switch`, 15:04 UTC). The image is
   `histor-histor:01416-20261219` (`sha256:4b3afaeb…`), with WARDEN 0.43.5. The checkpoint was unchanged (58), and a
   witness push right after got seven witness lines.
2. **v2 is backed up.**
   - `histor-log-v2-backup.timer` takes a pg_dump of v2 and a copy of its keys every day at 14:30 UTC, into
     `/var/backups/histor-log-v2`. The first run made an 11 MB dump.
   - The off-host borg backup (`histor-offhost-backup`, 02:00 UTC) now carries v2's keys and database as a second
     snapshot (`histor-log-v2-data.tar`, `histor-log-v2.sql.gz`), plus `/opt/histor-log-v2`, the logs.modelmarket.dev
     nginx site and its certificate.
   - The snapshot pair was tested on the host without borg: 10 KB of keys, a 13.6 MB dump. The first full run is
     tonight; check `/var/lib/histor-backup/last-run.json` (`pg_dumps: 2`, `log_v2`).
3. **Host scripts take their container from the environment.** The defaults are unchanged:
   - `histor-runtime-publish` (`HISTOR_RUNTIME_CONTAINER`) feeds MOMUS's runtime record. Only the two log containers
     are allowed.
   - `histor-export-dataset` (`HISTOR_LOCAL_API`, beside the existing container, volume and network variables).
   - Each old copy was kept as `*.before-v2-20261220`.
4. **The HESTIA agent `histor.witnessed@v1` knows both log keys.** It picks the key by the origin of the head
   HISTOR names as cosigned. Before the switch that head is the original log's. After the switch the agent proves
   v2's labels; before this change it would have answered "the checkpoint is for another log". Tests pass, including
   a recorded v2 head (size 58, seven witnesses) and a relabelled head that must fail.
   Deployed to the hearth with the owner's go-ahead (20 December). Live answer on the probe: `witnessed`, the original
   log at 5,501,999, six witnesses (GDB Security is off the original log's list since 19 December).

### Built and staged: used on switch day

5. **HISTOR 0.14.17** (main), as image `histor-histor:01417-20261220` (`sha256:b37ebfd6…`). It is the 0.14.16 image
   plus this release's files only; main had no other HISTOR change since 0.14.16. Hashes are in
   `histor-01417.sha256`; the build is `image-01417.sh`.
   - **The checkpoint and tiles follow the origin.** v2 published under histor.modelmarket.dev still serves
     `/log/v2/…` and names `https://logs.modelmarket.dev/log/v2/checkpoint` in its issuer. Without this, 0.14.16
     would have moved v2's tiles to `/log` and named the original log's `/checkpoint` as its own. That would have
     broken v2 for its witnesses on switch day.
   - **`HISTOR_WITNESS=0`**: v2 runs no witness. HISTOR's witness (`histor.modelmarket.dev/witness`, its key, and
     Canari) stays with the original instance. 0.14.16 would have started a second witness under the same name with
     another key.
   - **`predecessor` in `/api/v1/servers/{id}`** (`origin`, `record`), also with `?at=`, so labelsAt answers say where
     a moment before the switch is. Above the timeline, the desk offers the earlier readings ("Earlier readings … Show
     them", in five languages) and shows the original log's timeline for the server in place. Without script, the
     link opens the record as JSON. A link to the original log's desk page was dropped: that page reads
     `/api/v1/…` from the site root, which is v2 after the switch.
   - The full HISTOR suite passes (exit 0). The five new tests are in `tests/test_successor_instance.py`.
   - Probed offline on the host with v2's settings: health 0.14.17; issuer URL and tiles at
     logs.modelmarket.dev/log/v2; no witness and no `witness.key`.
6. **v2's switch-day settings** are in `/opt/histor-log-v2/switch-20261220/`, written by `stage.sh` from
   `compose.switch.yml`:
   - crawl and remote polling as on the main log;
   - `HISTOR_PUBLIC_BASE=https://histor.modelmarket.dev`;
   - `HISTOR_WITNESS=0`;
   - `HISTOR_PREDECESSOR_BASE=https://histor.modelmarket.dev/log`;
   - PostgreSQL limit 1536 MiB, `pids_limit` 256;
   - the main log's classifier, sandbox 1–3, revision-source, subregistry, sitemap-extra and crawl-worker settings,
     copied without printing a value.

   Deliberately not copied: `PQC` and `CHECKPOINT_MLDSA44` (decision 3), `WITNESS_LOGS`, the head witness and WAL
   settings (v2 has its own), `RECEIPT_ISSUERS` (the receipts log stays) and the operator token.
7. **Switch-day nginx** (`nginx-histor.switch`). `nginx-histor.live` is today's config. It was run in a second
   `nginx-pq` container on side ports on the host, and every route answered from the right container:
   - The site and API come from v2.
   - **The original log lives under `/log/`.** Its checkpoint and tiles are there as before. Its API by size and by
     label is at `/log/api/v1/…`: heads, `checkpoint/cosigned`, inclusion and consistency proofs, entries, labels with
     proofs, a server's record (`/log/api/v1/servers/{16 hex}`, with `?at=`), and the issuer. `/checkpoint` stays its
     address too. Nothing else of the old app is reachable (`/log/api/v1/servers` answers 404). The regex is quoted,
     because nginx needs quotes around `{16}`. `/witness/` goes to the original instance too: a malformed
     add-checkpoint gets its 400.
   - `/api/v1/labels/{id}` and `/proof`: v2 first. On a 404 the original log answers (label ids are UUIDs, unique
     across both logs).
   - `/api/v1/receipts/…`: the original container. The receipts log has its own tables, and the successor leaf does
     not freeze it.
   - `/witness/…`: the original container.
   - logs.modelmarket.dev is unchanged.

   An earlier draft put the original log's API under logs.modelmarket.dev `/log/v1/`. It was dropped: the
   witnessed agent may reach only histor.modelmarket.dev.
8. **`switch.sh`**: the switch day as steps, each checking its result and stopping on anything unexpected.
   - The steps, in order: `preflight`, `freeze`, `successor`, `final`, `predecessor`, `takeover`, `nginx`, `timers`.
   - `preflight` passed at 15:32 UTC.
   - The successor dry run was run against the live original log and wrote nothing (no `lineage_*` meta row).
   - That dry run found a trap: the container's `histor` script imports the old wheel in `/opt/venv`, whose
     `__main__` has no `lineage`. Only `python -m histor` loads the overlay under `/app/histor`, which the server runs.
     The lineage README's `histor lineage …` would have failed on switch day.

### Done in the evening (owner: «да, делай все четыре»)

- **The alerter knows a new log's first pass.** `histor_remote_keeps_pace` read v2's day one (70,754 of 70,754 due, no
  gap measured) as a backlog and would have paged two hours after the switch. With `lastGapMeanSeconds` null it now
  reports "first remote pass of a new log: N of M read", passes the stale-read note to the door checks, and pages
  only if the first pass is still under way after 24 h (`HISTOR_FIRST_PASS_GRACE_S`). Test in
  `tests/test_ecosystem_alert.py` (239 pass). Installed on skopos-vps; the previous copy is
  `ecosystem_alert.py.before-first-pass-20261220`.
- **The 0.14.17 image is on admin-vps** (`sha256:b37ebfd6…`, streamed from histor-new) for the MOMUS rebind. MOMUS is
  still bound to `4b3afaeb…`.
- **ERC-8004: histor.json is served with both DIDs** (v1 the original log, v2 the successor) at
  modelmarket.dev/.well-known/erc-8004/histor.json, from factory-vps `/var/www/erc-8004/`. The previous file is
  `/root/erc-8004-histor.json.before-v2-did-20261220`.
- **Mail to Emmanuel drafted**: PromoMaterials `outreach/histor-witness-successor-2026-12-10/09-emmanuel-switch-day.txt`.
  It is sent after the switch, with the final sizes filled in from `switch.log`, and it corrects the "size 3" of 19 December.

### Not needed after all

- **No table copy (decision 2).** `declaration_urls`, `declared_toolsets`, `revision_readings` and `signed_revisions`
  come from registry entries, declaration files and publishers' signed indexes. The crawler and the revision ingest
  read them again: v2 already holds 22 declaration URLs and 35 declared sets from its trial crawl. `watch_*` and
  `client_reports` are empty. `witness_logs` (Canari) stays with the original instance's witness.

## Switch day

Start right after the original log's crawl ends. Its crawls start about 19:45 UTC and end about 05:30–06:00 UTC.
Run on histor-new, in `/root/histor-v2-takeover-20261220`:

| Step | What it does | Time |
|---|---|---|
| `./switch.sh preflight` | all in place; changes nothing | 1 min |
| `./switch.sh freeze` | original log: crawl and remote polling off, recreate, wait until its tree holds for 5 minutes | 10 min |
| `./switch.sh successor` | dry run, then the successor leaf. **Irreversible.** | 1 min |
| `./switch.sh final` | wait for the witnesses to cosign the final head (push every 15 minutes) | 15–30 min |
| `./switch.sh predecessor` | dry run, then v2's leaf with ≥ 3 verified cosignatures | 1 min |
| `./switch.sh takeover` | v2 on 0.14.17 with the staged settings; checkpoint must not go back; issuer and witness checked | 5 min |
| `./switch.sh nginx` | the staged site; checks ten routes; restores the old site if `nginx -t` fails | 2 min |
| `./switch.sh timers` | export, peers and the runtime record follow v2 | 1 min |

Then, from the Mac:

- MOMUS rebind: `HISTOR_CONTAINER=histor-log-v2-log-1 HISTOR_SSH=… MOMUS_SSH=admin-vps scripts/ops/histor-momus/rebind.sh`.
  It is free: the vendored WARDEN is byte-identical.
- The alerter, before and after.
- The mail to Emmanuel (CrawlCheck): `09-emmanuel-switch-day.txt` with the values filled in.

About an hour of active work. After it, v2's first crawl runs about 10 hours in the background. It has no
observations, so it labels each server once: about 13,000 crawled servers and 70,000 remote endpoints, against the
sandbox budget of 8,000 a crawl.

After the switch:
- the old log's witness push stays every 15 minutes for about two months, then daily (owner, 13 December);
- a final backup of the original log, then its restore test, then drop its WAL slot (lineage README step 7);
- the HESTIA catalogue (`hestia/docs/agents`) is rebuilt with the agent's new source when the next HESTIA image is
  made. That rebuild also brings in `dynamis-check`, which another session added without docs.

## Files

- `v2-image.sh`: v2 onto the main log's image (switch / rollback). Ran today.
- `image-01417.sh`, `histor-01417/`, `histor-01417.sha256`: the 0.14.17 image for v2. Built today.
- `stage.sh`, `compose.switch.yml`: v2's switch-day settings. Ran today.
- `nginx-histor.switch` (switch day), `nginx-histor.live` and `nginx-logs.live` (today).
- `switch.sh`: switch day.
- Repo changes of the day:
  - `histor/` 0.14.17;
  - `histor/deploy/{histor_offhost_backup.py,histor_runtime_publish.py,export_dataset.sh,log-v2/histor-log-v2-backup.*}`;
  - `hestia-agents/agents/histor-witnessed`;
  - `deploy/erc-8004` and `awr/adoption/metrics/own-keys.txt` (v2's DID).
