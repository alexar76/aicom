# First external cosignature of log v2 — CrawlCheck, 2026-12-16

Emmanuel Orta (CrawlCheck) wrote on 15 December that he had checked the v2 log (checkpoint at size 3, vkey hash
029c1018, signature, root recomputed from the level-0 tile, leaf hashes against the entries tile) and found nothing
different, then that CrawlCheck's witness cosigned the size-3 checkpoint at 03:51 UTC on 16 December.

Checked here on 2026-12-16 (~10:00 UTC):

- `crawlcheck-cosigned-checkpoint.txt` = https://crawlcheck.io/witness/e4bd15e9e925e4bd993fb0f2e5291bf909cbc5495f20ea0ca8a2a779fe8f7774/checkpoint
  Its body (origin, size 3, root `abQ2I6Ds5R4oY3TRaFUB0hcGio3i4CLuFnXOFkOPXXE=`) and our log's signature line are byte
  for byte those of `v2-checkpoint-2026-12-16.txt` (https://logs.modelmarket.dev/log/v2/checkpoint).
- Witness vkey `crawlcheck.io/witness+f6b056e2+BCYE6WcaJVekqxEETT9IF/pKvxP7yZM6dLW65YDWpQpE`: the same string is on
  https://crawlcheck.io/witness and in `histor/deploy/witnesses.staging.json` (the key that already cosigns the old
  log). Key hash recomputed: f6b056e2 (SHA-256 of name, newline, 0x04, key).
- The cosignature line (c2sp.org/tlog-cosignature, cosignature/v1): key hash f6b056e2, timestamp 1797393073 =
  2026-12-16T03:51:13Z, Ed25519 signature over `cosignature/v1\ntime 1797393073\n` + checkpoint body: **verifies**.

This is the first external cosignature of v2. The switch procedure (README one level up) still waits for v2 being
listed with the Witness Network and the owner's yes.
