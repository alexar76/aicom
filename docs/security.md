# Security — first-run admin, HTTP hardening, sandbox

> Operational security for AI-Factory v2.1. Complements **[admin-panel-rbac.md](./admin-panel-rbac.md)** (roles) and **[configuration.md](./configuration.md)** (env vars).

---

## First admin account (no default `admin123`)

The container **does not** ship a known password. On an **empty** data volume (`admin.json` / `admin_users.json` missing), `entrypoint.sh` runs `python3 -m security.bootstrap_admin`.

| Situation | What happens |
|-----------|----------------|
| **Interactive TTY** (`./run.sh`, `docker compose run --rm -it app`) | Console prompts for **Admin password** + confirmation (min 8 chars, hidden input). User: `admin`. |
| **Non-interactive** (`docker compose up -d`) | Random password written to **`data/secrets/bootstrap_admin.txt`** (mode `0600`). Read once, then delete or rotate. |
| **Dev / demos only** | Set `AIFACTORY_DEV_BOOTSTRAP_PASSWORD=…` in `.env` (skips prompt; never in production). |
| **CLI** | `python cli/ai_company_cli.py init` — interactive bcrypt password (≥12 chars), separate from Docker entrypoint. |

After first login, change the password via **Admin → Users** (super_admin) or your operator process.

**Existing installs** with `data/config/admin.json` already present are **not** reset on upgrade.

---

## Public demo mode (`AIFACTORY_DEMO_READONLY=1`)

> **Disclaimer:** [magic-ai-factory.com](https://magic-ai-factory.com) is a **shared demonstration**. Admin login is **passwordless** (`admin`, empty password). The instance is **not** a private factory.

Set in root **`.env`** (persists across `docker compose build` / `up`; file is not committed):

```bash
AIFACTORY_DEMO_READONLY=1
```

The demo admin is every visitor, so admin **changes are refused by default**
(`web/backend/middleware/public_demo_readonly.py`). A `POST`/`PUT`/`PATCH`/`DELETE`
under `/api/admin` (or `/api/v1/admin`) returns **403** unless it is one of:

| Allowed on demo | Why |
|-----------------|-----|
| `POST /api/admin/auth/login`, `logout`, `webauthn/login/options` | Signing in and out |
| `POST /api/admin/settings` | Only the `factory_on_hold` soft hold; the route refuses every other key |
| `POST /api/admin/products/create` | Product creation within the normal limits |

The authenticated owner can also update routing rules after the separate owner sign-in.
The demo settings response shows the factory hold, focused product, autonomy mode and
automatic pipeline schedule. The full config, database details, visitor records, payment
claims, refunds, admin users and individual telemetry replays require a private factory.
The same restriction covers administrative handlers mounted on the payment, market,
treasury and sandbox Git routers. Admin sessions are bound to the current factory mode.
After installing this change or switching between demo and private mode, sign in again.

**Still allowed on demo:** sandbox preview (admin and storefront), pipeline browsing, product creation within normal limits. Storefront starts are rate-limited.

The admin UI reads `public_demo` from `GET /api/admin/auth/me` and shows a banner on **Settings**; backup/restore controls are hidden. Login page uses `GET /api/public/demo-config` to hide the password field when `passwordless_admin` is true.

**Self-hosted:** leave unset or `AIFACTORY_DEMO_READONLY=0`. Use bootstrap password, full Settings, and backup/restore.

Automation: `scripts/fill_production_env.py --public-url https://magic-ai-factory.com` appends `AIFACTORY_DEMO_READONLY=1` if missing. See [production-domain.md](./production-domain.md).

---

## Production guard (`AIFACTORY_PROD=1`)

For **real** production (not the public demo), set `AIFACTORY_PROD=1` in `.env`. Startup **refuses** to run if:

- `AIFACTORY_DEV_BOOTSTRAP_PASSWORD` is a known weak password (`demo123`, `admin123`, …), or
- The configured admin account still verifies as one of those passwords, or
- `AIFACTORY_DEMO_READONLY=1` is set (demo and prod flags are mutually exclusive).

Implementation: `security/prod_startup_guard.py` (entrypoint + FastAPI lifespan).

**Public demo** ([magic-ai-factory.com](https://magic-ai-factory.com)): use `AIFACTORY_DEMO_READONLY=1` only — do **not** set `AIFACTORY_PROD=1`.

There is **no** admin UI action to delete pipeline products; demo protection does not rely on hiding delete buttons alone.

---

## HTTP security middleware

| Control | Env / behavior |
|---------|----------------|
| **CSRF** (cookie sessions) | Default **on** (`AIFACTORY_CSRF_PROTECT=1`). Login sets `csrf_token` cookie; mutating `/api/admin/*` requests with `access_token` cookie must send header **`X-CSRF-Token`**. Bearer-only API clients (no session cookie) are unaffected. Admin UI sends the header automatically. |
| **FirewallManager** | Wired on every request: rate limits + explicit IP deny rules. Full default-deny ACL only when **`AIFACTORY_FIREWALL_ENFORCE=1`** (otherwise localhost + whitelist rules from `data/config/firewall_rules.json`). Optional encryption: `AIFACTORY_FIREWALL_RULES_FERNET_KEY`. |
| **Security headers** | `X-Content-Type-Options`, `X-Frame-Options`, **`Referrer-Policy`**, CSP, optional HSTS. With **`AIFACTORY_ENABLE_DEFAULT_CSP=1`** (compose default): API gets a strict CSP (`default-src 'none'`) via `main.py`; Next.js UI gets a UI-safe CSP via `web/frontend/middleware.ts`. Override API with **`AIFACTORY_CSP`**, UI with **`AIFACTORY_FRONTEND_CSP`**. |
| **Grafana** | **`GRAFANA_ADMIN_PASSWORD`** required in `.env` (compose fails without it). `fill_production_env.py` / `run-compose.sh` generate a random value when missing. |
| **LLM keys** | Not in `docker-compose.yml` `environment:` — use `.env`, `data/secrets/llm/*`, or `docker-compose.secrets.yml`. See [security-secrets.md](./security-secrets.md). |
| **LLM caps (multi-worker)** | **`LLMUsageGuard`** uses a file lock + shared `llm_usage_guard.json` so RPM and USD caps apply across all Uvicorn workers. |
| **Sandbox require container** | **`AIFACTORY_SANDBOX_REQUIRE_CONTAINER=1`** (compose default) — `SandboxIsolation` fails instead of subprocess fallback when Docker is unavailable. |
| **Secrets vault** | `AIFACTORY_SECRETS_VAULT_FILE` and `AIFACTORY_SECRETS_MASTER_KEY_FILE` can point to separate paths. |
| **JWT** | Persistent `data/secrets/jwt_secret.key` (Docker entrypoint; never empty `JWT_SECRET_KEY=` in compose). Optional `JWT_SECRET_KEY` env (≥32 chars) for non-Docker runs. |
| **Login rate limit persistence (H-5)** | Failed admin logins stored in SQLite **`data/state/security_store.db`** (`core/persistent_security_store.py`). Survives container restart; in-memory fallback if DB unavailable. Details: **[security-persistence.md](./security-persistence.md)** (RU/ES companions). |
| **OIDC nonce replay (H-3)** | After JWT `id_token` nonce check, nonce is atomically claimed in the same SQLite store (TTL ≤ 1h). Replay → login rejected; store failure → fail-open (logins not blocked). Override path: `AIFACTORY_SECURITY_STORE_DB`. See **[security-persistence.md](./security-persistence.md)**. |
| **LLM provider ids** | On startup, `auto_migrate_provider_ids()` renames legacy keys in `model_providers.yaml` and `llm_calls.jsonl` (`AIFACTORY_AUTO_MIGRATE_PROVIDER_IDS=1`, default). |
| **WebAuthn 2FA** | Passkeys as alternative to TOTP (`mfa_method`: `webauthn` \| `totp`). Env: `AIFACTORY_WEBAUTHN_RP_ID`, `AIFACTORY_WEBAUTHN_ORIGIN`, `AIFACTORY_WEBAUTHN_RP_NAME`. |
| **CI security benchmark** | `scripts/run_security_benchmark.sh` — pytest subset for CSRF, firewall, audit, sandbox, usage guard, WebAuthn helpers. |
| **Dependency / SAST CI** | `scripts/run_dependency_audit.sh` — Bandit (fail High), pip-audit, npm audit. Workflow: `.github/workflows/security-scan.yml`. Tracker: [audit-remediation.md](./audit-remediation.md). |
| **Generated-product npm gate** | Every Security agent run audits the product's actual npm lockfiles, including dev dependencies. High/critical findings, missing or stale locks, and incomplete audits block the default security gate and enter the Developer repair loop. Full evidence, input SHA-256 hashes and the check time are saved in `data/security/<product-id>/security_report.json`. |

---

## Generated-product npm checks

`web/backend/services/npm_dependency_check.py` discovers npm projects throughout the
product tree, excluding installed dependencies and build/sandbox directories. It verifies
manifest/lock dependency declarations and validates the resolved dependency tree with
`npm ls --package-lock-only --all --json --offline --ignore-scripts --include=dev`
before the advisory audit. This rejects truncated locks that npm audit alone can report as clean.
It supports npm lockfile versions 2/3 and workspace members sharing a root lock.
`npm-shrinkwrap.json` blocks the check until migrated: it overrides package-lock.json during
installation, so auditing the latter would not establish coverage of the installed tree.
Each run queries the advisory registry again; a previously clean report is not reused.
The audit uses temporary copies of manifests and locks, no product `.npmrc`, no credentials
from the factory environment, and no installation or lifecycle scripts. It includes development
dependencies and has a 120-second overall audit budget.

The Developer receives affected files, packages, severity and available fix information.
During a security repair it updates dependency declarations and compatibility code. The
factory then invokes `npm_dependency_repair.py`: npm generates the matching lockfiles and
applies compatible advisory fixes itself, including backend and tooling roots without a
frontend build. It operates on temporary metadata copies, with lifecycle scripts disabled,
and validates the resolved tree and a fresh audit before copying valid changes back. Major
upgrades remain the Developer's responsibility; `npm audit fix --force` is never used.
Malformed target locks can be regenerated from valid manifests. Unrelated npm projects do
not participate in that repair. Registry package versions and internal local packages are
supported; dependencies requiring Git/external-source resolution need an isolated build worker.
The factory saves `data/code/<product-id>/npm_dependency_repair.json`, tracks generated files
in the code manifest and sends the candidate through QA/build/tests and Security again.
Repair success alone does not mark the product complete. Registry or
tooling failures also block the handoff; they require a successful retry, not a declaration
that dependencies are safe. Non-npm products skip this check. The existing global
`AIFACTORY_SECURITY_GATE_STRICT=0` override still disables the security pipeline gate;
keep its default enabled for production.

Auto-recovery also performs a fresh npm check immediately before marking a product complete;
an earlier clean repair report cannot substitute for checking its current dependency files.
The recovery verification stores that evidence and stays failed on remaining vulnerabilities,
unavailable registry/tooling or invalid reports.

The catalog publisher independently audits the staged lockfiles, including dev dependencies,
before publication and fails closed on unavailable tooling/registry or malformed audit reports.
The former `AICOM_CATALOG_ALLOW_NPM_HIGH` bypass is no longer supported. These checks
validate the files being processed; changing local source does not update an already published
GitHub catalog or deployed application. Publishing and deployment remain separate operator
actions subject to the workspace's permissions.

Tests: `tests/test_npm_dependency_check.py`, `tests/test_npm_lock_completeness.py`,
`tests/test_factory_npm_security_integration.py`, `tests/test_npm_dependency_repair.py`,
`tests/test_developer_npm_repair.py` and `tests/test_product_catalog_npm_gate.py` cover the
checks, actual dependency-file writes and repair feedback offline.

## Audit log hash chain

Tamper-evident audit entries live under **`data/logs/audit/audit-*.jsonl`**. Each line chains `previous_hash` → `hash`. The logger updates the in-memory chain tip **before** durable append and syncs from disk on each write (crash-safe).

`SecurityManager` writes login/security events to the **hash-chain only** when `AuditLogger` is available (`get_audit_logs` reads from the chain). Legacy flat `data/logs/audit.jsonl` is a fallback if the chain cannot be initialized.

## Automated tests

| Module | Covers |
|--------|--------|
| `tests/test_csrf_middleware.py` | CSRF block/allow, login exempt, Bearer-only |
| `tests/test_firewall_middleware.py` | HTTP rate limit, `AIFACTORY_FIREWALL_ENFORCE` ACL |
| `tests/test_sandbox_isolation_hardening.py` | Container mode `docker run` hardening flags |
| `tests/test_security_hardening.py` | Bootstrap password, firewall permissive mode, audit chain |
| `tests/test_security.py` | FirewallManager unit, AuditLogger, SecurityManager |
| `tests/test_persistent_security_store.py` | Rate-limit persistence, nonce replay, SecurityManager integration |
| `tests/test_oidc_nonce_replay.py` | OIDC `verify_id_token` first-use vs replay |
| `tests/test_agent_handoff_audit.py` | Pipeline `agent_handoff` hash-chain events |

## Agent-to-agent handoff audit

Each time the pipeline **queues the next agent** (normal flow, peer-review block, QA/security gate, runtime test, monitoring refresh), an **`agent_handoff`** entry is appended to the same tamper-evident chain as admin security logs (`data/logs/audit/audit-*.jsonl`).

| Field | Meaning |
|-------|---------|
| `actor` | `agent:{from_agent}` (who finished or triggered the transition) |
| `resource` | `pipeline/{product_id}` |
| `details.from_agent` / `details.to_agent` | Handoff endpoints |
| `details.reason` | e.g. `sequential`, `peer_review_block`, `qa_gate`, `security_gate` |
| `details.output_fingerprint` | Key names + digest only — **not** LLM body text |

**Admin API:** `GET /api/admin/agent/handoffs?limit=200&product_id=…`  
**Security tab:** search `agent_handoff` in the audit log viewer (same chain as login events).

---

## Sandbox and Docker

| Topic | Guidance |
|-------|----------|
| **Static preview containers** | `network=none`, `cap-drop ALL`, `no-new-privileges`, non-root user, read-only root + tmpfs. |
| **Compose previews** | Optional internal bridge (`AIFACTORY_SANDBOX_PREVIEW_NETWORK_ISOLATION=1`, default) — no outbound internet from generated stacks. |
| **Host access from factory container** | **`host.docker.internal:host-gateway` is not enabled by default** (reduces escape surface). For Ollama/LLM on the host: `docker compose -f docker-compose.yml -f docker-compose.host-gateway.yml up -d`. |
| **Trust model** | Factory container with Docker socket can start sibling containers — treat the host as a high-trust boundary. |

---

## Landing / UI copy language

Pipeline agents follow **`LANGUAGE_SYSTEM`** (see `llm/content_languages.py`):

- **Admin → New product → Landing & UI copy language** — `auto` or a fixed locale (`ru`, `en`, `es`, `de`, …).
- **`interface_locale`** — sidebar language (`en` / `ru` / `es`) passed at product create as default when the brief is silent.
- **Architect** emits `content_language`; **Developer** sets `<html lang="…">` and all visible strings accordingly.
- Mixed / unclear brief → **English**; clear Russian/English brief → matching language.

Supported codes include: `en`, `ru`, `es`, `de`, `fr`, `pt`, `it`, `pl`, `uk`, `tr`, `zh`, `ja`, `ko`, `ar`, `hi`, `id`, `vi`.

---

## Production checklist (security)

1. Do **not** set `AIFACTORY_DEV_BOOTSTRAP_PASSWORD` in production.
2. Rotate admin password after bootstrap; restrict `data/secrets/` permissions.
3. Set **`JWT_SECRET_KEY`** and **`AIFACTORY_CORS_ORIGINS`** to your public origin only.
4. Enable **HTTPS** + `AIFACTORY_ENABLE_HSTS=1` behind a reverse proxy.
5. Consider **`AIFACTORY_FIREWALL_ENFORCE=1`** only after whitelisting operator IPs in firewall rules.
6. Use **`docker-compose.host-gateway.yml`** only when the factory must reach services on the host.
