# The compact manifest signature: Machina admitted by the assay (owner, 2026-12-04: «Machina: принять диалект»)

From the growth review of 2026-12-04 (`PromoMaterials/outreach/growth-points-2026-12-04.md`, point 1): Machina
(mach402.dev), the one outside implementation of the hub protocol still knocking, had been pending on modelmarket.dev
since 2026-10-19. The assay refused its manifest every day: `signature is a string, not an object (spec §7.3.1)`. We
wrote to the operator on 2026-10-29 and 2026-11-02; nothing changed.

## What its signature is

Checked 2026-12-04 against its live documents (`/.well-known/ai-market.json`, `/ai-market/v2/manifest`): the bare
base64 string is a valid Ed25519 signature, under the `signer_public_key` it advertises, over the **whole manifest
without `signature`**, keys sorted, compact separators, `ensure_ascii=false` — byte for byte our
`Signer.object_canonical`, the canonical `/.well-known/ai-market.json` is signed with. Over the five-field manifest
canonical (§7.3.2) it does not verify. It signs a fresh manifest on every request; every one tried verified.

## Change (this commit)

- `aimarket-hub/aimarket_hub/signing.py`: `verify_manifest_signature` hands a string signature to the new
  `verify_compact_manifest_signature`: Ed25519 over `object_canonical(manifest)` under the pinned/advertised key;
  refused when the peer has a pinned ML-DSA key or the hub requires post-quantum signatures (a bare string has no room
  for ML-DSA). The object form is unchanged. The assay and the crawler both verify through this function.
- `aimarket_hub/federation_assay.py` `_why_unsigned`: a string that does not verify over the whole manifest says so and
  names both ways out; a valid compact string refused for post-quantum policy says that.
- `aimarket_hub/validator.py` (fallback check) and `aimarket-protocol/schemas/manifest.json`: `signature` is the
  §7.3.1 object or a non-empty string.
- `aimarket-protocol/spec.md`: new §7.3.2.1 «Compact manifest form (whole document)», and the two places that said
  every signature is an object. The negative vector `manifest-signature-bare-string.json` (a bare string over the
  five-field canonical) stays negative.
- `aimarket-protocol/conformance/run.py`: the live manifest check accepts the compact form when it verifies.
- Tests: `aimarket-hub/tests/test_compact_manifest_signature.py` (8: accepted form, every field covered, other key /
  no key, the five-field bare string still refused, no post-quantum downgrade, the object form unchanged, schema and
  fallback check, an assay end to end); one assertion in `test_federation_assay.py` follows the new message.

## Checks before the rollout

- `run_assay("https://mach402.dev")` with this code, live (one unpaid POST to one of its tools, as the hub's own
  assay does): verdict **pass** — schema, signature, freshness, same-origin all true; sandbox `url_extract` answered
  402 with x402 on eip155:8453, $0.005; `sandbox_judge` not consulted (no judge token locally).
- Conformance runner: vectors pass; `--hub https://mach402.dev` → «live manifest verifies in the compact form
  (§7.3.2.1)» (one other failure there: their `/ai-market/v2/federation/peers` is 404 — theirs);
  `--hub https://modelmarket.dev` → all 35 checks pass.
- Hub tests, whole suite: 4,488 passed, 68 skipped, 5 failed. The same 5 fail on a clean copy of the same commit
  without this change (`test_mandates_hardening` job tree, `test_pipeline_provider` free graph, two
  `test_subcontract_example` fixed-price cases — 502 from a stub — and `test_terminal_search_evidence`, a JS test that
  needs a DOM): they are older and not touched here. The signature-related files (assay, signing, encodings, PQ,
  peer identity, CLI onboarding, the new file): 188 passed.

## Rollout (apex, factory-vps)

Kit `kit/` (copied from `../audit-fixes-rollout-2026-12-02/kit`, names changed), server folder
`/root/hub-compact-manifest-20261204`. The running `federation_assay.py` differed from main in one default string (the
judge model, which the env sets), so `files/federation_assay.py` is the running file plus this change; `signing.py`,
`validator.py` and `manifest.json` were equal to main and are main plus this change. `build.sh` checked every running
file's hash before building; the smoke ran inside the new image from `/app`, offline: `smoke ok`.

- First attempt 09:36:52 UTC stopped before touching the container: the kit lacked `service_env.py`
  (`rollout_container.py` imports it). Added, rolled again.
- Rolled 2026-12-04 09:37:56 UTC, right after a payout run (only `themis` borrows the namespace); database backup
  `/root/hub-backups/modelmarket-hub-pre-compactsig-20261204T093756Z.db` (7.1 MB). Image
  `modelmarket-hub:3.22.0-compactsig-20261204` (`sha256:9cc98064…`), previous `modelmarket-hub:3.22.0-regids-20261203`
  (`sha256:b68e97e4…`), previous container kept as `modelmarket-hub-security-prev-1796377077184258557`. Healthy;
  `/ai-market/v2/health`, `/.well-known/ai-market.json`, `/ai-market/v2/manifest`, `/federation/peers` 200; THEMIS 200;
  the four files in `/app` have the hashes of `expect.txt`; our own manifest still verifies in the object form; the
  payout unit is not failed.
- 09:39 UTC, `POST /ai-market/v2/federation/assay` (admin, token read inside the container) for `https://mach402.dev`:
  verdict **pass**, `manifest_signed` true, sandbox 402 on x402 eip155:8453 at $0.005, the judge model found the
  challenge coherent; auto-admitted (`trusted`, `indexed`, not quarantined). One crawl (admin `POST /federation/crawl`):
  Machina is in `/federation/peers` as active (23 peers, 1 pending: mirage.fyi, which serves no well-known), its 8
  tools are in the catalogue, and `GET /ai-market/v2/search?intent=extract text from a pdf` lists its `pdf_extract`
  and `pdf_extract_large`; `intent=scan python code for secrets` lists `scan_python` first.
## Rollout to the other five hubs (owner: «остальные хабы тоже перекатай»), 2026-12-04 11:19–11:23 UTC

Open alerts read first: only "the disk of oracle is filling up"; nothing on the hubs. Every container ran
`audit2-20261202:<name>` and held exactly the four files the apex held before the change (same hashes as
`kit/hub-apex/expect.txt`), so `kit/hub/` is the apex's files with the same `expect.txt`. `build.sh` checked the hashes
and that no container holds files its image lacks; the smoke passed in each new image and failed in each running one
(`… is not of type 'object'`). The Independent hub runs from a venv without docker and without a schema directory (the
validator uses its fallback check), so `kit/indep/indep_compactsig.sh` copies its venv and replaces three files
(`signing.py`, `federation_assay.py`, `validator.py`); its smoke passed in the new venv and failed in the old one
(`signature is required`). Server folder on each host: `/root/hub-compact-manifest-20261204`; logs in `logs/`.

| hub | host, unit | switched | new | previous (rollback) | DB copy |
|---|---|---|---|---|---|
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | 11:19:02 | `compactsig-20261204:modelmarket-hub` (`73fe7a00…`) | image `audit2-20261202:modelmarket-hub` (`0ee2af79…`), container `modelmarket-hub-security-prev-1796383143181703065` | `/root/hub-backups/modelmarket-hub-pre-compactsig-20261204T111902Z.db` |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 11:20:04 | `compactsig-20261204:signal-hunt-hub-1` (`6fa5615f…`) | `audit2-20261202:signal-hunt-hub-1` (`f5a20e84…`), `signal-hunt-hub-1-security-prev-1796383205170991982` | `…/signal-hunt-hub-1-pre-compactsig-20261204T112004Z.dump` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 11:21:04 | `compactsig-20261204:modelmarket-hub-uni` (`67736dd8…`) | `audit2-20261202:modelmarket-hub-uni` (`0d802b0b…`), `modelmarket-hub-uni-security-prev-1796383266641117350` | `…/modelmarket-hub-uni-pre-compactsig-20261204T112104Z.db` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | 11:21:46 | `compactsig-20261204:attested-memory-hub-hub-1` (`6f789d32…`) | `audit2-20261202:attested-memory-hub-hub-1` (`da50b6ca…`), `attested-memory-hub-hub-1-security-prev-1796383308183687685` | `…/attested-memory-hub-hub-1-pre-compactsig-20261204T112146Z.dump` |
| independentai.network/hub | indep `independentai-hub.service` | 11:22:32 | venv `/opt/independentai/venvs/hub-compactsig-20261204`, drop-in `zzzz-compactsig-20261204.conf` | `./indep_compactsig.sh rollback` (venv `hub-audit2-20261202`) | none (Postgres; the change has no migration) |

Checks after each switch: health, well-known, manifest, federation peers 200 locally and on the public URL; healthy,
0 restarts, no traceback; the four (three) files with the new hashes. Then, inside every hub (read only, nothing
admitted): Machina's live manifest from `https://mach402.dev` passes the schema and **verifies** on the canary, hunt,
uni, Independent and the apex. **On hub.attestedmemory.net it is still refused, by design**: that hub runs with
`AIMARKET_PQC_REQUIRE=1`, and a bare string has no room for ML-DSA; the assay now says so ("the compact signature … is
VALID, but this hub requires post-quantum …") instead of "a string, not an object". Machina announced to the apex only:
no other hub has assayed it, and none was asked to.

## Rollback

Apex: `cd /root/hub-compact-manifest-20261204 && bash roll_hub.sh modelmarket-hub modelmarket-hub:3.22.0-regids-20261203
http://127.0.0.1:9083/ai-market/v2/health,http://127.0.0.1:9460/health` (after a payout run, as `roll_apex.sh` waits
for). Other containers: the same script with the previous image of the table and the hub's health URL (canary
`127.0.0.1:9083`, hunt `9084` + `signal-hunt-postgres-1`, uni `9183`, attested `9084` + `attested-memory-hub-postgres-1`,
path `/ai-market/v2/health`). Independent: `cd /root/hub-compact-manifest-20261204 && ./indep_compactsig.sh rollback`.
Code: revert this commit.
