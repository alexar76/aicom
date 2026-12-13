# DYNAMIS: our model store, placement on a provider GPU, privacy tiers (2026-12-12)

The owner asked on 2026-12-12 for a turnkey way to choose our own model from our store (pulled from Hugging Face),
run it on a DYNAMIS provider's GPU, and keep prompts and answers from the provider where that is possible.

All times are UTC. The code is commits 2650025c5 and e93aed243, plus the CLI and record commit, all in local `main`.
Docs: `dynamis/docs/private-models.md` and `dynamis/docs/private-models.ru.md`.

## What is live

| Piece | Where | Check |
|---|---|---|
| Model store `dynamis-store-1` | competing-lab, compose `dynamis`, `127.0.0.1:8742`; public at `https://dynamis.modelmarket.dev/store/`; quota 6 GB, keeps 8 GB free | `/store/healthz`; store key `store-ba829204790677eb` (`uFO6p0UpYJ9xPaxXtyR/5i/wl32tdbU/QEa7XPBdBAQ=`) |
| Relay `dynamis-server:private-models-2650025c5` | competing-lab, the same relay, rolled from main (the store runs the same image; main's later `store.py` differs only by two code-scan comments, 3eb934ec0) | Running files match `releases/private-models-2650025c5/next.sha`; `/v1/privacy`, `/v1/seal/keys`, `/v1/placements` and `/market/v1/sealed` answer |
| Key broker | Inside the relay, key `kbs-61be235c3932ee1a` (`/v1/privacy`) | No `config/attest-policy.json` exists yet, so no image measurement is published and no provider is confidential |
| nginx `/store/` | competing-lab | `nginx -t` passed; the template equals the repo's |
| Test provider `pc21907da26da1a8d0e7e` | The pilot Mac, in its own `~/.dynamis-store-test` | Runs agent 0.2.0 built from e93aed243 with `-placed-only on -accept-placements on`; its access is `owner` (trusted-inference token only), except 12:13–12:15 UTC when it was `public` for the paid hub call; payout wallet `0x6E94…6C9c` |

The owner's own Mac provider `p63a34763158190ce5311` (paused by the owner) was not touched. The test provider serves only
the placed model (placed-only mode), so it does not expose the owner's LM Studio models around that pause.

## End-to-end run

1. **Pull** (09:57). `Qwen/Qwen2.5-0.5B-Instruct-GGUF`, file `qwen2.5-0.5b-instruct-q4_k_m.gguf` plus `LICENSE`.
   - Revision `main` resolved to commit `9217f5db79a2…`.
   - Licence `apache-2.0`, accepted explicitly. Not gated.
   - 491 MB arrived in 8 s.
   - SHA-256 `74a4da8c…` equals Hugging Face's LFS record, and the LICENSE file's git blob SHA-1 matches too.
   - Content digest `sha256:a40b1def…`.
   - The signed manifest is in `store-manifest-qwen2.5-0.5b-instruct.json`. The signature was verified locally with
     the store key.
2. **Placement** `pl-54695f280c74` (09:59 to 10:07). The relay sent the signed document and a 6-hour token to the test
   provider.
   - The agent checked the signature, the digest and the store host.
   - It downloaded the file with resume (about 1 MB/s through the Mac's VPN) and checked its SHA-256.
   - It put the file in `~/.lmstudio/models/dynamis/qwen2.5-0.5b-instruct/` and loaded it through LM Studio's
     `/api/v1/models/load`.
   - The relay lists it with `source: store`, `storeModel` and `contentDigest`.
3. **Calls** (`calls.json`, `cli-sealed.json`):
   - Plain call through the relay with the trusted-inference token: 200 in 0.59 s, answered by
     `qwen2.5-0.5b-instruct` on `pc21907…`.
   - **End-to-end sealed** call (HPKE, `/market/v1/sealed`): 200 in 0.38 s. The secret phrase was not in the envelope
     the relay saw, and the provider's answer was opened by the sender only.
   - The same envelope replayed: 400, `this sealed request was already served`.
   - CLI `dynamis-models.py call … --via sealed`: "Paris." in 0.62 s.
   - CLI `--privacy confidential`: refused locally ("no provider … with a valid confidential certificate"). Nothing was
     sent.

4. **Paid call through modelmarket.dev** (12:13 UTC, `hub-paid-call.json`). The owner allowed up to three paid test
   calls ("можно" here; «Да, разрешаю» to the parent session). One was made; it proved the path, so the other two
   were not spent.
   - Buyer: a new operator test account, key label `dynamis-e2e-test 2026-12-12 (operator test buyer)`, account
     `acct_d77c70558580e4bc`, opened by the hub admin with a $0.01 operator grant. The key is only in
     `/root/dynamis-e2e-buyer.json` on factory-vps (mode 600). The old test buyer's key was lost with a wiped scratch
     folder, and the hub keeps only key hashes.
   - Provider `pc21907…`, payout wallet `0x6E94c380d908531f9822035d6cc4c8D2B0186C9c` (ours: the hub's
     `AIMARKET_DYNAMIS_PACK_WALLET`, publisher account `acct_aa35e2c73a7f3353`), price $0.10 per million output
     tokens; the buyer rate with the DYNAMIS fee is $0.111111.
   - Access was set to `public` for the call (the paid path routes only to public providers) and back to `owner` at
     12:15 UTC.
   - `POST https://modelmarket.dev/ai-market/v2/dynamis/chat/completions` with `X-Max-Charge-Usd: 0.0001`: 200 in
     1.62 s, answer "Paris", 41 prompt and 2 output tokens.
   - Charge: $0.00001, the ledger's smallest unit (2 tokens cost less and round up). Receipt
     `dyn_59090adb67c02ca8816cba72462b6a4e`, signed by the hub (Ed25519 + ML-DSA-65). Buyer ledger rows: `grant`
     $0.01, `hold` $0.00001, `capture` $0.00001. Balance afterwards $0.00999.
   - **No tape row and no payout line.** The direct `/dynamis/chat/completions` route captures the buyer's credits
     and writes nothing to the hub tape and nothing to the provider or publisher. Only the `dynamis.chat.pack@v1`
     listing (sold through invoke) credits the publisher. The provider earned nothing for this call; see follow-ups.
   - The paid path also carries `"privacy": "confidential"` through `_paid_quote` and `paid_chat_complete`; that
     part is unit-tested only, since no provider is confidential.

## What each privacy tier guarantees

| Tier | Holds on | Prompts and answers readable by |
|---|---|---|
| `provider-visible` | Every current provider: Mac, RTX laptop, any host without confidential computing | The provider's administrator or root; our relay for unsealed calls |
| `provider-visible`, end-to-end sealed | Same | The provider only, not the relay |
| `confidential` | An AMD SEV-SNP VM plus an NVIDIA Hopper/Blackwell GPU in CC mode, attested; image measurement published by us | Nobody on the provider's side. This does not cover physical memory attacks or side channels, and it trusts AMD, NVIDIA and our image |

Confidential is implemented and tested, but it is not live on any provider: no provider has that hardware.

- **SNP verification.** `attest.py` verifies a real AMD Milan SEV-SNP report (go-sev-guest test vector) through VCEK,
  ASK and ARK to AMD's root, which is pinned by SHA-256 and was fetched from kdsintf.amd.com on 2026-12-12.
- **NVIDIA tokens and the whole flow.** These are tested with synthetic keys. Covered: refusal of debug guests, unknown
  measurements, replayed nonces, swapped keys, a missing GPU and non-Hopper/Blackwell GPUs.
- **TDX** is refused (not implemented).
- **To make it live:**
  1. Rent or own an SEV-SNP host with an H100/H200 or Blackwell GPU. This is a spend, so the owner decides.
  2. Build and measure a confidential VM image (agent `-enclave` plus engine, models on in-VM encrypted storage), then
     publish its measurement in `config/attest-policy.json`.
  3. Provide the GPU evidence helper (NVIDIA nvtrust) and enable `DYNAMIS_NRAS=1` (plus `DYNAMIS_AMD_KDS=1` if the host
     does not supply the VCEK).

## Rollback, on competing-lab (state in `/opt/dynamis/releases/private-models-2650025c5/`)

```
cd /opt/dynamis
cp releases/private-models-2650025c5/docker-compose.before.yml docker-compose.yml     # relay b4e821ae6, no store
docker compose up -d --force-recreate --no-deps --no-build server && docker compose rm -sf store
cp releases/private-models-2650025c5/nginx-before.conf /etc/nginx/sites-enabled/dynamis.modelmarket.dev && nginx -t && systemctl reload nginx
cp releases/private-models-2650025c5/provider-ids.before config/provider-ids
cp releases/private-models-2650025c5/trusted-providers.before.json operator/trusted-providers.json
```

`store-data/` holds the store's signing key and blobs, and `store-secrets/` holds its admin token. Keep both: the agent
pins this store key.

## Follow-ups

- **Release agent 0.2.0.** It is built locally only. The signed release needs the offline key (`build.sh` with
  `DYNAMIS_RELEASE_KEY`). Installers do not yet offer `-accept-placements`.
- **Provider payout on the direct paid route.** `/dynamis/chat/completions` captures buyer credits but credits no one:
  no publisher share, no tape row. It should credit the quote's wallet (less the fees) the way the pack listing does.
- **Paid sealed calls.** They need metering: the relay cannot count tokens inside a sealed answer.
- **LM Studio idle unload.** If LM Studio unloads a placed model, the agent does not reload it.
- **Test provider.** It runs from this session's shell. Stop it with `kill` of the agent process. To remove it, delete
  `pc21907…` from `config/provider-ids` and the trusted registry.
