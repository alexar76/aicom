# HISTOR audits and witnesses Canari's log — 2026-12-05

Owner, 2026-12-05, on a list of ideas from the outside-signals review: «1-6 делаем». Idea 1: Canari
(github.com/lanbass869-cell/canari) keeps an append-only Merkle log (RFC 9162, c2sp checkpoint, cosigned by four
witnesses); its checkpoint code is pinned against HISTOR's published test vectors, and it is the project whose WARDEN
adapter (warden PR #15) we merged. HISTOR has a c2sp.org/tlog-witness of its own
(`histor.modelmarket.dev/witness+87df9f83+BHmgo3SRWlaehFMgWBDIOWFgs1V2YQS+ufBcg/ht6kw/`) that knew no log.

## What runs

`scripts/ops/peer-log-witness/peer_log_witness.py` (stdlib + `cryptography`), daily 14:10 UTC on the HISTOR host
(`histor-peer-log-witness@canari.timer`, as `nobody`), config `/etc/histor-peer-logs/canari.json`
(= `scripts/ops/peer-log-witness/canari.json`). It downloads Canari's whole log (`log.jsonl`, `heads.jsonl`,
`public_key.json`, `checkpoint.txt`, `witnesses.json`, ~80 KB from raw.githubusercontent.com) and checks, without using
Canari's own audit output:

- every entry is canonical JSON with `seq` = position;
- every signed head: Ed25519 signature, root recomputed from the entries, `prev` = SHA-256 of the previous head body,
  sizes never shrink, no head removed (a first head with `prev` fails);
- the key is the pinned one (keyid 81a26c41…, vkey 7887c0a8);
- the copy kept from the last run is a byte prefix of today's log and head list;
- the checkpoint: origin, log signature, size and root; the listed witnesses' cosignatures (reported).

Then it hands the checkpoint to HISTOR's witness with a consistency proof from the witness's last size. Public output:
https://histor.modelmarket.dev/peer-logs/canari/ — `report.json`, `history.jsonl`, `checkpoint-cosigned.txt` (after the
witness signs). nginx block `/peer-logs/` in `histor/deploy/nginx/histor.modelmarket.dev.conf` (live copy equal to
the repo file before and after; previous: `/root/histor-site.pre-peers-20261205`).

First run on the host 2026-12-05 18:16 UTC (`--no-submit`): ok. 83 entries, 25 signed heads (newest size 82, root
c3cf63a1…), one entry not yet signed; heads 1–4 predate the `prev` field; 4 of the 5 witnesses Canari lists
cosigned size 82 (witness.gdbsecurity.com did not).

Tests: `histor/tests/test_peer_log_witness.py` — tree and proofs against `histor.merkle`, tampering (changed entry,
removed head, bad signature, bad seq, other key, wrong checkpoint, rewritten history), and HISTOR's real witness
(`/witness/v1/add-checkpoint` through the app) co-signing what the script submits, including a 409 and retry.
9 passed, 1 skipped (Postgres variant). The real Canari checkpoint verifies under `histor.checkpoint`.

## Witness switch-on (scheduled)

The witness reads its log list at start, so it needs `HISTOR_WITNESS_LOGS=/data/witness-logs.json` and a recreate
on the same image (`sha256:42755167…`). Kit `kit/` → `/root/histor-witness-canari-20261206/` on the HISTOR host:
`enable.sh` checks image, compose file (host = repo before: 7cfb8b06…; after: d41701fb…), idle crawl/push/peer
checks, writes `witness-logs.json` (65532, 644), adds the compose line and the `.env` line, recreates, checks routes,
`knownLogs`, the ML-DSA key file, then runs the audit once (first contact, old size 0). Any failure restores the
compose file and `.env` and recreates. `./enable.sh rollback` does the same by hand.

Transient timer `histor-witness-canari-enable` at 2026-12-06 07:00 UTC runs `enable_when_idle.sh` (waits for the crawl
to end; gives up after 10 h). Result in `enable.log`. After it: MOMUS rebind from the Mac
(`scripts/ops/histor-momus/rebind.sh`) — the image is unchanged, rebind anyway before MOMUS's daily run.

## Telling Canari

Draft: `PromoMaterials/outreach/canari-witness-2026-12-06.md`, for warden PR #15 (our repository, the conversation
with Canari's author). Only after `checkpoint-cosigned.txt` exists, and not on a day the account already posted.
