# HISTOR signs its checkpoints with an ML-DSA-44 key of its own — LIVE 2026-11-28 12:24Z

**Why.** After HISTOR learned to read ML-DSA-44 cosignatures the same day (`../histor-mldsa44-2026-11-28/`), its own
signatures were still Ed25519 only. c2sp.org/tlog-checkpoint lets a log authenticate itself with an ML-DSA-44
checkpoint cosignature under its origin. Owner, 28.11: «сделай».

## Change (main 5ad52c7ad)

- `HISTOR_CHECKPOINT_MLDSA44=1` (off by default; `docker-compose.yml` passes it): every checkpoint the log serves
  carries a second line under the origin, right after the Ed25519 one — key type `0x06`, a key of its own.
- The line is made on demand, never stored: the time on it is the head's own `timestamp` and the signature is the
  deterministic variant, so a tree size always gets the same bytes (256 lines cached in memory; one signature takes
  tens of milliseconds).
- Key: `checkpoint-mldsa44.key`, a 32-byte seed on the data volume beside `issuer.key`, mode 0600, made on the first
  start with the setting on. The database records its key id and the first tree size it signs
  (`meta.checkpoint_mldsa44_key_id`, `meta.checkpoint_mldsa44_from_size`); a later start without the file, or with
  another key, is refused (`KeyMismatch`). Heads made before the key carry no such line.
- `GET /api/v1/issuer`: `checkpoint.mldsa44.{vkey, fromTreeSize}`. Spec §4.4, operations notes, CHANGELOG.
- The Ed25519 line is unchanged and stays the one a `histor-tlog/2` verifier must check.
- Tests: two new (the key's lifecycle and refusals end to end; a witness cosigning a note that carries the line,
  and a witness configured with the ML-DSA-44 key alone). Whole suite on SQLite and PostgreSQL 18: passed.

## Rollout (HISTOR host `/root/histor-mldsa44-own-20261128`, kit in `kit/`)

Before: production and `latest` were `sha256:586f5504…`; four of the five files were main's before the change, and
`app.py` differed from it by one import statement reflowed for the linter (commit 87c0cbaf3), nothing else; the
host's compose file was main's; no crawl running.

- `build.sh`: `histor-histor:mldsa44-own-20261128` = `sha256:ff8a4522e025f7a33a5b9b9bbde6e76222018e2bc73cbb0df9663bdeffa51262`;
  `smoke.py` inside it with no network (key made once, a head after it signed and verified, a head before it not
  signed, a restart keeps the key).
- `switch.sh`: 12:22:56Z start, 12:23:20Z healthy, 12:24:19Z SWITCH-OK. Eleven routes 200; key file 32 bytes, mode
  600, owner 65532; `meta`: key id `537b6c8e`, first size 3,795,477; the checkpoint at size 3,795,481 carried both
  of the log's lines and both verified inside the container; vendored WARDEN still 0.39.0. `.env` got
  `HISTOR_CHECKPOINT_MLDSA44=1`, the compose file and `/opt/histor/histor` were updated (previous copies in the
  kit directory on the host). `switch.log`.
- MOMUS (admin-vps): image copied there, `skopos-warden-quality rebind sha256:ff8a4522…`, `live-image.json` names it.

Rollback: `/root/histor-mldsa44-own-20261128/switch.sh rollback` (old image, compose file and `.env`), then on
admin-vps `skopos-warden-quality rebind sha256:586f5504177a35ff73ed8462493a4e7744ec242117958295f6ddbe7acde261ec`.
The key file and the two `meta` rows stay; the old code reads neither, and turning the setting on again continues
with the same key.

## After (server UTC)

- 12:30:37–12:30:55Z, the first scheduled witness push with the new line on the note: all six witnesses that
  answered cosigned it (`stored 7 cosignature line(s) at size 3795542`: six Ed25519 and one ML-DSA-44);
  witness.gdbsecurity.com answered 429, its daily limit, as in the pushes before the change.
- Checkpoint at size 3,795,542 (`checkpoint-3795542.txt`, 7,610 bytes, read through another host): nine lines, every
  one verified with HISTOR's code — the log's Ed25519 and ML-DSA-44 lines, six Ed25519 cosignatures and the
  ML-DSA-44 cosignature of staging.witness.transparency.goog (`verify_saved.py`, `checkpoint-verified.txt`). Both
  ML-DSA-44 lines also verified with Go's `crypto/mldsa` (`checkpoint-go-check.txt`). The time on the log's
  ML-DSA-44 line equals the head's `timestamp` (`sth-3795542.json`).
- Application log: no traceback after the switch.

## Open

- The key exists only on the host's data volume until the nightly backup (02:47Z and 03:54Z) has taken it.
- The witness network's log list names the log's Ed25519 key only; nothing was sent to anyone about the new key.
- HISTOR as a witness for other logs still cosigns with Ed25519 (`witness.key`).
- Direct connections from the workstation to this host stalled from about 12:03Z (TCP connects, no data; three
  other hosts read the service normally, no ban rule on the host); the work after that went through factory-vps.
