# DYNAMIS store by approval, placements inside one hub, the /admin "Models" section (2026-12-12)

The owner's request (2026-12-12), in their words:
- «ограничим этот механизм наружу по умолчанию и сделаем его по дефолту внутри экосистемы конкретного хаба»;
- «хранилище … тоже сделаем доступным только для своего хаба»;
- «модели будут требовать одобрения для скачивания»;
- «сами модели не смогут качать их с хаггинг фейса»;
- «удобная круто выглядящая админка под паролем»;
- «доки на 5 языках».

Code: main `6f50687bc` (with `9675db590`, the isolated installers, which this roll also serves). Docs:
`dynamis/docs/store-and-placements.{md,ru,es,fr,zh}.md`.

## What changed

- **Store: only by approval.**
  - `POST /store/v1/candidates` inspects a Hugging Face repository and downloads nothing.
  - `POST /store/v1/candidates/{id}/approve` downloads exactly the approved files at the inspected commit and records
    the approval in the signed manifest.
  - `POST /store/v1/pulls` answers `410`.
- **Store: closed to strangers.** Listing and manifests need the store's administration token, which only the relay
  holds; files need a placement token; the "public" flag is gone.
- **Placements.** By default (`DYNAMIS_PLACEMENT_SCOPE=ecosystem`) they go only to providers the operator trusts on
  this relay. `open` is the operator's explicit choice. The owner's consent and isolation are still required.
- **/admin, "Models" section.** Inspect, choose weights and extras, accept the licence, approve, watch the download,
  place on an ecosystem GPU, withdraw, delete. Behind the existing operator password.

## Rolled on competing-lab

| Services | Image | Rolled (UTC) | Rollback |
|---|---|---|---|
| `server` (relay) and `store` | `dynamis-server:store-approval-81d784e0d`, built from `git archive main` (`releases/store-approval-81d784e0d/src.tar`) | 2026-12-12 18:31:22 | `cd /opt/dynamis && cp releases/store-approval-81d784e0d/docker-compose.before.yml docker-compose.yml && docker compose up -d --force-recreate --no-deps --no-build store server` (previous: relay `isolation-3ced8d680`, store `market-34e39b018`) |

**Before rolling:**
- Every file of the running relay equalled the `3ced8d680` tree, and every file of the running store equalled the
  `34e39b018` tree, checked with `sha256sum -c` inside both containers.
- Since those builds, `dynamis/server` had changed only by this session's commits (`bcbb91bf3`, `9675db590`,
  `6f50687bc`).
- Open alerts: the oracle and pingblip disks only.

**Checked after:**
- Both containers are healthy with 0 restarts, and their files equal main (`next.sha`).
- From outside:
  - `/healthz`, `/v1/privacy`, `/admin`, `/admin-models.js` and `/store/v1/key` answer 200.
  - `/store/v1/models`, a manifest, a model file and `/store/v1/candidates` answer 401, and so does `POST
    /store/v1/pulls` without a token.
  - `/store/healthz` says only `{"ok": true, "version": "0.1.0"}`.
- On the host, with the operator token (not printed), `GET /v1/operator/store` reports:
  - scope `ecosystem`;
  - the store with 1 model (`qwen2.5-0.5b-instruct`), 0.49 of 6 GB used and 14.8 GB free on disk;
  - 2 providers online.

## Checked before the roll

- **Tests:** relay 69 passed / 1 skipped (store approval flow, closed reads, 410, ecosystem scope, the admin password
  for placements, operator endpoints).
- **Browser check, on a local store and relay with generated test values only,** on desktop and at 375 px:
  - inspect `Qwen/Qwen2.5-0.5B-Instruct-GGUF` (commit, licence, 9 weights files with the GPU memory each needs);
  - inspect `bartowski/SmolLM2-135M-Instruct-GGUF`; the form refuses to approve until the licence is accepted;
  - approve `Q2_K` (88 MB, apache-2.0): the download shows progress, the model is listed with its digest, source
    commit and approval time, and deleting it brings the store back to empty.
- **Defects the browser check found:**
  - the inspect endpoint's request model was declared inside the router, so FastAPI read it as a query parameter
    (fixed and covered by a test);
  - small files showed "0.00 GB";
  - "fits on 0 of 0 GPUs" said nothing useful;
  - the licence pill overlapped the title on mobile.

## Notes

- **Installers.** The relay now also serves the isolated installers (`install.sh --isolated`). The signed release
  manifest still lists the previous `install.sh` until the next signed release, and the Windows `-Isolated` path waits
  for that release.
- **Agent.** No agent change was needed for this request. Agent 0.2.2, with the named-engine fix, is still unsigned.

## Second roll: licence check, sale decisions, structure check, admin networks, audit (18:46:48 UTC)

Code: main `ccd20055e`. Image: `dynamis-server:governance-ccd20055e` for both `server` and `store`.

Rollback:
`cd /opt/dynamis && cp releases/governance-ccd20055e/docker-compose.before.yml docker-compose.yml && docker compose up -d --force-recreate --no-deps --no-build store server`
(previous: `store-approval-81d784e0d` for both).

**What it adds:**
- The licence check at inspection: rules over the licence id, then an OpenAI-compatible analyser (DeepSeek by default)
  over the public licence text. Both are advice.
- A sale decision per model: sell, internal or blocked. Store models not cleared for sale stay off the open market.
- A GGUF structure check before signing.
- Allowed admin networks and an audit log, shown on `/admin`.

**Before rolling:**
- Both containers' files equalled `81d784e0d`.
- Main had changed `dynamis/server` only by `ccd20055e`.
- Open alerts: oracle and pingblip disks, and a new "disk of competing-lab is filling up" at 85 % (14 GB free).
  DYNAMIS images share their layers, so the new one adds megabytes.

**Checked after:**
- Both containers are healthy.
- From outside: `/store/v1/models` and `/v1/operator/governance` answer 401; `/admin` answers 200.
- On the host, with the operator token:
  - `qwen2.5-0.5b-instruct`, approved before decisions existed, got its policy from the rules: **sell** (licence
    apache-2.0). The audit log shows `policy.migrate`.
  - A fresh structure check of its real GGUF passes: version 3, 291 tensors, 26 metadata keys, chat template present.
  - The analyser shows the DeepSeek preset (`https://api.deepseek.com/v1`, `deepseek-chat`) with no key. Its test call
    answers "no API key is set for the licence analyser".

## The analyser on prod, and a third roll (19:38:27 UTC)

**The key.** With the owner's approval, the direct DeepSeek key was copied host to host, never printed, into
`/opt/dynamis/operator/licence-analyser.key` (0600, the container user). `/admin` shows it masked.

**Live checks:**
- The test call: `deepseek-flash`, the model name the API reports, at `https://api.deepseek.com/v1`, answered in 1.0 s.
- `Qwen/Qwen2.5-0.5B-Instruct-GGUF` (apache-2.0): the rules and the analyser both say allowed. The analyser quoted the
  Apache grant to "use, offer to sell, sell".
- `bartowski/aya-23-8B-GGUF` (cc-by-nc-4.0, no licence file in the repo): the rules said not allowed, but the analyser,
  seeing no text, said unclear, and the final verdict came out **unclear**. That was a bug: a non-commercial id must
  not be softened.

**Fix.** `076632527` makes a "not allowed" from either check win. It has a test and a line in the five-language docs.

**Rolled** as `dynamis-server:licfix-076632527`, both services.
- Rollback: `cd /opt/dynamis && cp releases/licfix-076632527/docker-compose.before.yml docker-compose.yml && docker
  compose up -d --force-recreate --no-deps --no-build store server` (previous: `governance-ccd20055e`).
- Re-review of Aya: the rules say not allowed, the analyser says unclear, and the final verdict is **not allowed**.
- Both containers are healthy, with 0 restarts and files equal to main.

## Later the same evening

- **The key again.** The parent session also copied the DeepSeek key, with the owner's words «Да, перенеси», from
  attested `/root/argus/.env`. The value is the same as in helios and lottery, compared by hash. `GET /models` on
  DeepSeek lists `deepseek-flash` and `deepseek-v4-pro`.
- **The model name.**
  - Setting the analyser's model to `deepseek-flash` explicitly broke it. That name thinks first; with 900 tokens it
    returned an empty answer and only `reasoning_content` (`finish_reason: length`).
  - `deepseek-chat`, the same model without thinking, answers JSON in about 1 s. Prod was set back to `deepseek-chat`
    on `/admin`; both changes are in the audit log.
  - Main `595a4e0` gives reasoning models 4000 tokens and names the failure plainly. It is not
    rolled: the running relay differs from main only in `licence.py`, `governance.py` (a comment) and their test.
- **Disk.** With the owner's yes, the parent session measured the old DYNAMIS images first. Each has only 10 kB to
  0.6 MB of its own layers (about 3 MB for all 18), so it kept them as rollbacks and pruned only the build cache
  (393.7 MB). The disk stays at 85 %. The space is held by `/srv/aicom-backups/admin-vps` (24 GB), `/root/mfa-study`
  (13 GB, protected study data), containerd (14 GB) and `/var/lib/histor-sandbox` (5.4 GB); none of it is DYNAMIS. The
  store's 6 GB quota cannot grow on this host; bigger models need another disk or host, which is the owner's decision.

## Open

- **The provider-switch test.** A dry call to another OpenAI-compatible provider was tested only in unit tests,
  against a stub. Using the OpenRouter key for it needs the owner's approval to move that key too.
- **Disk.** competing-lab is at 85 %. Candidates to free, all ask-first:
  - about 20 older `dynamis-server` and `dynamis-node` tags (several are rollback images);
  - 393 MB of reclaimable build cache.
