# Hub 3.28.0 on seven hubs · 27 December 2026 UTC

Owner: «Что ещё не сделано - делай / к публикациям готовь только». The release is everything in main's hub package since
3.27.0 (`8784b9fd6`), four files:

| File | What changes |
|---|---|
| `tee_attestation.py`, `nitro_attestation.py` (new) | a real check of an AWS Nitro document: the COSE signature, the certificate chain to AWS's published root (by fingerprint), the expected PCR values. A custom root no longer accepts a forged document |
| `landing.py` | "TEE Escrow" is called what it is: escrow until the answer passes a check |
| `__init__.py` | version 3.28.0 |

Five hub images also carry the plugin `aimarket-tee` 2.0.1, which imports the rewritten module. Its `plugin.py` 3.0.0 went
into the same layer (`expect-plugin.txt`); hub.attestedmemory.net and independentai.network do not have the plugin.
No setting, no migration. No hub publishes an attestation, before or after: this fixes the check, it adds no enclave.
Release note: `aimarket-hub/docs/release-3.28.0.md`. PyPI still serves 3.26.3 and 2.0.1; publishing waits for the owner.

## How

The 3.27.0 kit with a new tree. `sync_tree.sh` writes `expect.txt`; before each build the running files must be one of
main's versions, after it they must equal main's. `smoke.py` (built by `mk_smoke.py` from `smoke_body.py`) checks AWS's
genuine documents offline in the new image and fails on the old one; it also catches a plugin that was left behind.

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| MOMUS's copy (admin-vps), after a rehearsal on a copy of its data with 3.28.0 and back to 3.27.0 | 07:12:24 | `ecosystem-aimarket-hub-1-security-prev-1798355544266834332` |
| hub.modelmarket.dev | 07:12:40 | `modelmarket-hub-security-prev-1798355560637504583` (competing-lab) |
| hunt.modelmarket.dev | 07:12:50 | `signal-hunt-hub-1-security-prev-1798355570301266246` |
| hub.attestedmemory.net | 07:13:28 | `attested-memory-hub-hub-1-security-prev-1798355608367357671` |
| uni.modelmarket.dev | 07:13:29 | `modelmarket-hub-uni-security-prev-1798355609668485453` |
| independentai.network/hub | 07:13:31 | `bash /root/hub-3280-20261227/indep.sh rollback` (venv `hub-3270-20261226`) |
| modelmarket.dev, right after a payout run, only THEMIS in its namespace | 07:14:40 | `modelmarket-hub-security-prev-1798355680136598003` (factory-vps) |

Database copies: `/root/hub-backups/*-pre-3280-20261227T07*`; Independent's roll makes none. Host copy of the kit:
`/root/hub-3280-20261227`.

## After

- Files equal main in all seven (5 of 5, or 4 of 4 without the plugin); health `ok` 3.28.0; restarts 0, no tracebacks.
- `snapshot.py` before and after (`before.txt`, `after.txt`) differs only in the hub's and the plugin's version.
- Payout runs 07:15:43, 07:16:54, 07:18:03 and 07:19:12: finished. THEMIS healthy in the new namespace.
- `live_check.mjs` on a real free call: 16 of 16 on modelmarket.dev, hub.modelmarket.dev, hunt.modelmarket.dev,
  hub.attestedmemory.net and independentai.network/hub.
- **Not checked on a delivered answer:** uni.modelmarket.dev (no free capability there) and MOMUS's copy.

Trap for the next kit: in zsh `$T:modelmarket-hub` applies the `:m` modifier and gives an invalid tag. Write `${T}:...`.
