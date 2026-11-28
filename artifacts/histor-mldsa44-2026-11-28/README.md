# HISTOR reads and verifies ML-DSA-44 checkpoint cosignatures — LIVE 2026-11-28 11:32Z

**Why.** c2sp.org/tlog-cosignature defines two cosignature algorithms and says ML-DSA-44 SHOULD be used for new
deployments; c2sp.org/tlog-witness says witnesses SHOULD use it. HISTOR read Ed25519 only: a type-`0x06` verifier
key was refused as "unsupported key type", and the second line a witness answers with was dropped unread by
`witness-submit` ("a line for another key of the same witness (e.g. ML-DSA): not ours to check"). Found on
2026-11-28 while checking the six checkpoint-signature cases johnInarti posted in x402-foundation/x402#4457
(`../x402-4457-checkpoint-cases-2026-11-28/`). Owner, 28.11: «давай устраним пробел, потом ответим».

## Change (main ac7bd6976)

- `histor/checkpoint.py`: `VerifierKey.parse` reads a type-`0x06` key (1,312 bytes; the length is checked per key
  type). `cosigned_subtree()` builds the `CosignedSubtree` bytes; `verify_cosignature()` checks an ML-DSA-44
  checkpoint cosignature (8-byte time + 2,420 signature bytes, FIPS 204, empty context) as well as the Ed25519 one.
  A missing library is `MLDSAUnavailable`, never "invalid". The library is dilithium-py 1.4.0, the `pqc` extra,
  already in the image for the federation signature.
- `histor/cosign_cli.py` (`witness-submit`): a witness entry may list further keys under `vkeys`; every line that
  verifies under a listed key is kept, a line under an unlisted key is dropped, a line under a listed key that does
  not verify fails the run.
- `histor/store.py`: the table keeps one row per (size, witness name), and the row held one line. It now holds one
  line per key of that witness, in the same row — no migration, and an older image serves such a row unchanged. The
  header `Histor-Witnesses` still counts a witness once.
- `histor/witness.py`: HISTOR as a witness accepts a log that authenticates itself with an ML-DSA-44 key
  (tlog-checkpoint allows it); a list naming such a key without the library is refused at start.
- `deploy/witnesses.staging.json`: the ML-DSA-44 key of `staging.witness.transparency.goog/ring-any-bells`
  (key id `5774b075`, read from https://transparency.dev/witnesses/ on 2026-11-28) beside its Ed25519 key.
- Spec `docs/spec/transparency-log.md` §4.4, §8.1, §8.2, §10; `docs/operations.md`; CHANGELOG (Unreleased). §8.2 also
  said the push runs every 10 minutes (144 a day); the timer runs every 15 (96 a day) since 21 Nov, and the text now says so.

Not in this change: HISTOR's own keys. The log signature (type `0x01`) and the cosignatures HISTOR gives as a
witness (type `0x04`) are Ed25519.

## Checks

- `test-vectors/vectors.json` gains `checkpoints.mldsa44`: the size-8 checkpoint cosigned with ML-DSA-44 under a key
  derived from a fixed seed (deterministic variant), the `CosignedSubtree` bytes, and four lines to refuse (a
  flipped signature bit, a timestamp changed after signing, the signature moved to another cosigner name, and to
  another tree size). The rest of the file is byte-for-byte what it was (compared after regeneration).
- Made by dilithium-py; checked by Go 1.27.1 `crypto/mldsa` in `histor/test-vectors/mldsa44-check` (shares no code
  with it): the seed gives the key, the same 130 `CosignedSubtree` bytes, the cosignature verifies, signing again
  gives the same 2,420 bytes, the four refusals are refused — `go-check-output.txt`.
- HISTOR's own parser and verifier over johnInarti's six cases (gist revision
  `21fc92b1cbd68abcec40f5d8f0d1c575bca38d1d`, `vectors.json` SHA-256 `21804ef9…38b6`, read as data, its scripts not
  run): all six as the file says — `histor_on_gist_cases.py`, `histor-on-gist-cases-output.txt`. Before the change
  the first case stopped at the first ML-DSA-44 key ("an Ed25519 vkey carries one type byte and 32 key bytes").
- Tests: `tests/test_checkpoint.py` (+7: the structure byte for byte, key lengths, what the signature commits to,
  garbage never raises, the missing library, a witness answering with two lines end to end through the HTTP API and
  the store, a log with an ML-DSA-44 key), `tests/test_spec_vectors.py` (+1). Whole suite on SQLite and a throw-away
  PostgreSQL 18: passed, 8 skipped (the optional `datasets` reader). `ruff check`: clean.

## Rollout (HISTOR host `/root/histor-mldsa44-20261128`, kit in `kit/`)

Before: production ran `sha256:9414eb56…`; the tag `latest` pointed to `sha256:bf552735…` (the same image plus the
heldfast peer module of 27 Nov; tagged `histor-histor:pre-mldsa44-20261128`); the four files in the running
container, in `latest` and in `/opt/histor/histor` were main's before this change; `/etc/histor/witnesses.json` was
the repository's list; database at migration 27; no crawl running. Open alerts: disks of oracle, attested and
pingblip (other hosts, open for days).

- `build.sh`: `histor-histor:mldsa44-20261128` = `sha256:586f5504177a35ff73ed8462493a4e7744ec242117958295f6ddbe7acde261ec`,
  FROM the `latest` of the moment plus the four files; `smoke.py` inside it with no network (the vectors, the four
  refusals, the witness list, two lines of one witness on a fresh store; one verification took 40 ms).
- `switch.sh`: 11:31:37Z start, 11:32:05Z healthy on the new image, 11:32:40Z SWITCH-OK — ten routes 200, migration
  27, the modules carry the change, vendored WARDEN still 0.39.0; `/opt/histor/histor` and
  `/opt/histor/deploy/witnesses.staging.json` updated; the witness list installed (7 witnesses, 8 keys). `switch.log`.
- MOMUS (admin-vps): image copied there, `skopos-warden-quality rebind sha256:586f5504…` → `live-image.json` names
  it, build digest `18221b00…` unchanged.

Rollback: on the HISTOR host `/root/histor-mldsa44-20261128/switch.sh rollback` (application back on `9414eb56…`,
`latest` back on `bf552735…`, `/opt/histor` files and the witness list restored), then on admin-vps
`skopos-warden-quality rebind sha256:9414eb56dd1474d0020d90776737a15906b6ab304d7d3eab7c214f4bf358fa94`. No
database step: nothing in the schema changed, and the old code serves a stored row with two lines as it is.

## After (server UTC)

- 11:30Z, the last push by the old code: the witness of staging.witness.transparency.goog answered and one line was
  kept; the cosigned checkpoint at size 3,795,093 had 7 signature lines (the log's and six Ed25519 cosignatures;
  witness.gdbsecurity.com answered 429 that round).
- 11:45:37–11:46:06Z, the first scheduled push by the new code (`histor-witness-push.timer`, not started by hand):
  that witness's two lines were both verified and kept, `stored 8 cosignature line(s) at size 3795189`, exit 0.
- The checkpoint at size 3,795,189 (`checkpoint-3795189.txt`, 4,467 bytes, served at
  https://histor.modelmarket.dev/api/v1/log/checkpoint/3795189 ) carries 9 signature lines: the log's, seven Ed25519
  cosignatures and one ML-DSA-44 cosignature (key id `5774b075`, time 2026-11-28T11:46:07Z, 2,420 signature bytes).
  `Histor-Witnesses: 7`. Every line verified from outside with HISTOR's code and the repository's witness list
  (`verify_live.py`, `live-checkpoint-verified.txt`); the ML-DSA-44 line also with Go's `crypto/mldsa`
  (`verify_live_mldsa44.go.txt`, `live-checkpoint-go-check.txt`).
- Application log after the switch: no traceback in 16 minutes.
- x402 #4457 read at 11:47Z: 11 comments, none after 05:13:22Z.

## Found, not changed

- HISTOR's own signatures stay Ed25519: the log's signature line and the cosignatures it gives as a witness.
  An ML-DSA-44 line of its own on the checkpoint (the log as its own cosigner, tlog-checkpoint) is the owner's
  decision; it needs a new long-lived key.

## Host clock, fixed the same day (owner: «Да, почини»)

Found while reading the push log: the witnesses' cosignature times were about 16 s ahead of the host's journal.
`timedatectl`: `NTPSynchronized=no`; systemd-timesyncd running since the boot of 17 Nov with Ubuntu's default
`ntp.ubuntu.com` and `Packet count: 0`, its journal a list of "Timed out waiting for reply". A plain SNTP query from
the host timed out for 21 public servers (ntp.ubuntu.com, Google, pool.ntp.org, PTB, Apple, NIST, Netnod, AWS,
Facebook, Microsoft, nic.cz, Hetzner, the gateway) and was answered by `time.cloudflare.com` only (both of its
addresses, 1–2 ms): offset +15.938 s, the same as against the host's own hardware clock, factory-vps and admin-vps.

- 11:51:58Z: `/etc/systemd/timesyncd.conf.d/10-aicom-ntp.conf` (`NTP=time.cloudflare.com`,
  `FallbackNTP=ntp.ubuntu.com`; copy in `histor/deploy/timesyncd-aicom-ntp.conf`), service restarted.
- 11:52:14Z: "Initial clock synchronization", the clock stepped forward 15.9 s; `NTPSynchronized=yes`.
- After: within 0.3 s of factory-vps (the reading includes the ssh round trip); HISTOR container healthy, not
  restarted, no error in its log or PostgreSQL's, `/health`, `/checkpoint`, `/api/v1/stats` 200, no failed unit.
- The other eight hosts read the same minute: all `NTPSynchronized=yes`.
- Tree heads and labels issued between 17 Nov and 11:52Z on 28 Nov carry times up to 16 s early. Nothing watches
  clock synchronisation on any host; an alert for it does not exist.
