# MOMUS Treasury: no cross-origin access by default (2026-12-12)

Switched 2026-12-12 15:02:24 UTC on admin-vps, from an outside code review (`TREASURY_CORS_ORIGINS` defaulted to `*`).
Code: aicom main 92b86d755.

| | image |
|---|---|
| live | `aicom-security:momus-treasury-cors-20261212` = `sha256:fe1086ac2775…` |
| rollback | `aicom-security:momus-treasury-pre-cors-20261212` = the image that ran, `sha256:ef3c552ce439…` (`audit-20261202:momus-treasury`); `/root/treasury-cors-20261212/treasury.sh rollback` |

**The compose file named another image.** `/root/momus-deploy/docker-compose.prod.yml` pointed the service at
`aicom-security:momus-treasury-hc-live-20261031` (`531ed241`, 31 October), while the container ran `ef3c552c`, built
2026-12-02 by another session. A plain `docker compose up` would have rolled the Treasury back five weeks. The kit
built FROM the running image, and the compose file now names the new tag; a rollback points it at the pre-cors tag
(the image that ran), not at the October one.

Compared before the roll (rule of 2026-12-07): of the Treasury's own files only `treasury/service.py` (this fix) and
`treasury/__init__.py` (version: main 0.1.5, image 0.1.0) differed from main; both were overlaid. `explainer.py` was
already equal. Nothing else in the image changed.

The compose file: image tag, and `TREASURY_CORS_ORIGINS: ${TREASURY_CORS_ORIGINS:-}` (was `:-*`). The previous file is
kept on the host as `/root/treasury-cors-20261212/docker-compose.prod.yml.pre-cors-20261212` (it holds secrets; not
copied here). `.env` sets no `TREASURY_CORS_ORIGINS`.

## Checks

- `treasury.sh switch`: `/health` and `/ledger` 200; no `access-control-allow-origin` for `Origin: https://evil.example`;
  `POST /authorize` without a token answers 422 as before the switch (the body is validated before the token);
  `treasury.__version__` 0.1.5; restarts 0.
- After: `TREASURY_CORS_ORIGINS` empty in the container; momus-backend reads `http://momus-treasury:9401/health` (200)
  and keeps polling `/vault` and `/ledger`; https://momus.modelmarket.dev/treasury/health and `/treasury/ledger` 200.
- No payout was in progress (the two hours before: only `/vault` reads from momus-backend).
