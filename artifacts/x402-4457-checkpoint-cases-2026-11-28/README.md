# x402-foundation/x402#4457: checkpoint-signature cases checked, verifier-key cases added (2026-11-28)

On 28 November johnInarti posted six checkpoint-signature cases for the receipt-anchor proposal
(C2SP signed-note, tlog-checkpoint, tlog-cosignature; Ed25519 and ML-DSA-44) and suggested a verifier-key
case for the vector set we cut the day before:
https://gist.github.com/johnInarti/0e06898fff2aa45c99bcd4b943a5a487

## What was checked (09:27-09:37 UTC)

- The gist's `vectors.json` (revision `21fc92b1cbd68abcec40f5d8f0d1c575bca38d1d`, SHA-256 `21804ef95e2001191b691c86e092761cc2db81aa124cab89c58b0bb1fef338b6`) was read as data. Its scripts were not run.
- `gocheck/` is our own check, Go standard library only (`crypto/mldsa`, `crypto/ed25519`; Go 1.27.1), so it
  shares no code with the gist's signer (OpenSSL 4.0.3) or its verifier (@noble). Output: `gocheck-output.txt`.
  - all four verifier keys parse and their key IDs recompute;
  - the published test seeds give the published public keys;
  - the six cases come out as the file says, signature by signature;
  - the ML-DSA-44 signature of `pq-cosigned`, signed here again from the seed (deterministic variant, empty
    context), is the same 2,420 bytes;
  - the inclusion proof of `anchor_example` folds to the checkpoint's root.
- C2SP texts read from github.com/C2SP/C2SP main: signature type 0x06 is "Timestamped ML-DSA-44 checkpoint
  cosignatures"; tlog-cosignature says ML-DSA-44 SHOULD be used for new deployments, tlog-witness that witnesses
  SHOULD use it.

## What we add

- The '+' trap is not a post-quantum one. An Ed25519 verifier key has 44 base64 characters, so about every second
  key holds a '+'. Of the seven witness keys that cosign histor.modelmarket.dev/log, four do (krabbel.ct.ipng.ch,
  staging.witness.transparency.goog/ring-any-bells, witness.gdbsecurity.com, witness.navigli.sunlight.geomys.org);
  the key IDs were matched against the cosigned checkpoint of tree size 3,792,874 (09:36 UTC), whose seven
  cosignatures are all Ed25519 (0x04).
- A public witness already publishes an ML-DSA-44 key: staging.witness.transparency.goog/ring-any-bells, key ID
  5774b075 (transparency.dev/witnesses, read 2026-11-28). The cosignature it gives our log is still the Ed25519
  one (2e1a8dc9).
- `mcp-tool-set-digest/vectors/vkey-cases.json`: 16 verifier keys, six to accept and ten to refuse, with what
  readers in Python, JavaScript and Go answer (`scripts/vkey/`, `scripts/vkey_cases.py --check`, part of
  `scripts/check.sh`). Kept apart from `jcs-subset.json`, which is RFC 8785 only.
- HISTOR's own key parser already split at the first two '+'. A regression test with two of the witness keys was
  added (`histor/tests/test_checkpoint.py`).

## Found on our side, not changed

HISTOR reads Ed25519 keys only (0x01, 0x04): `VerifierKey.parse` refuses a 0x06 key, and a cosignature line under
one would not be verified. No witness sends us one yet.

A comment in the gist's `gen.py` gives the timestamp 1795800000 as 13:20Z; it is 2026-11-27T17:20:00Z. The
vectors do not depend on it.
