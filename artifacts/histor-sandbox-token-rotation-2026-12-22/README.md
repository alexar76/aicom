# HISTOR package sandbox token rotated · 22 December 2026 UTC

Why: on 22 December an agent session printed the value of `HISTOR_SANDBOX_TOKEN` into its chat while grepping env
names by prefix. Owner: «перевыпусти», then «доделай», «и проверь что все работает». The sandbox firewall admits only
HISTOR's host (151.243.171.216), so the leaked value alone was of little use from elsewhere; it was rotated anyway.

The token is the bearer secret between HISTOR and the gVisor package sandbox (`histor/sandbox/histor_observe.py`,
`hmac.compare_digest`). It lives in four places; all four now hold the new value (sha256 prefix `ae33b85b`, old
`4e08fca4`). Only those prefixes were printed. The value is kept nowhere else, not locally either: if it is lost,
generate a new one and put it in the same four places.

| Place | What reads it | Done (UTC) |
|---|---|---|
| competing-lab `/etc/histor-sandbox.env` (0640 root:histor-sandbox) | `histor-sandbox.service` | 08:25, service restarted, active |
| histor-new `/opt/histor-log-v2/operator.env` (0600) | `histor-log-v2-log-1` (log v2, `env_file` in compose.yml) | 08:26:28, `docker compose -p histor-log-v2 -f compose.yml up -d --no-deps --no-build --pull never log`; same image `histor-log-v2:01422-20261222`, no in-container changes (`docker diff` empty beforehand) |
| histor-new `/opt/histor/.env` (0600) | the frozen original `histor-histor-1` | file only. The original does not crawl (`HISTOR_CRAWL_INTERVAL_S=0`), so it was not recreated; its running env keeps the old, now refused, value until its next recreate |
| admin-vps stopped container `histor-histor-1` | MOMUS quality (`/opt/momus-quality/histor_runtime.py`, `cold_sandbox_credentials` reads `.Config.Env` of this exited container) | 08:27. The old one renamed `histor-histor-1-pre-rotate-20261222` (kept). New one: same image (`sha256:6885e25a…`), env copied with only the token replaced, `--network none --entrypoint true`, exited 0. `cold_sandbox_credentials()` returns all three values, token prefix `ae33b85b` |

Each edited file has a copy `<file>.pre-rotate-20261222` beside it (old value, now refused). The helper
`rotate_sandbox_token.py` (token from stdin, edits in place keeping mode and owner) was removed from the hosts after use.

## Checks

- From v2 with its env: `GET /no-such-path` with the token → 404 (authorised); from the original's running env (old
  token) → 401. Sandbox log shows both from 151.243.171.216. `sbx_auth.py` is the probe.
- `GET /selftest` from v2 with the new token: 200, `runsc` true, gVisor kernel, trace, DNS logger, network observation.
- v2 healthy, 0.14.22, `crawl_running` false; public `/health`, `/api/v1/servers`, a server record 200. No tracebacks.
- MOMUS binding unchanged and right: runtime record and `live-image.json` both name `sha256:9beacd00…`. Next MOMUS
  quality run 23 December 03:23 UTC; next v2 crawl about 16:33 UTC today (first real sandbox use with the new token).

## Left

- `histor-histor-1-pre-rotate-20261222` on admin-vps and the `.pre-rotate-20261222` files hold the old value. They can
  go once the next crawl and MOMUS run pass; removal is the owner's call (container removal on a HISTOR host is
  ask-first).

## 23 Dec 2026: old-value copies removed (owner: «Удаляй»)

MOMUS's daily run 20261223T032314 passed on the new token (`status: passed`), so the copies holding the old, refused
value were removed at 20:40 UTC, by exact path, with the owner's yes:

- admin-vps: container `histor-histor-1-pre-rotate-20261222` (`docker rm`, no `-v`; its anonymous volume
  `a9ad7457…` and the image `histor-histor:prod-6885e25a-20261208` stay, the current `histor-histor-1` uses the same image);
- competing-lab: `/etc/histor-sandbox.env.pre-rotate-20261222`;
- histor-new: `/opt/histor-log-v2/operator.env.pre-rotate-20261222`, `/opt/histor/.env.pre-rotate-20261222`.

After: `histor-histor-1` still exited (as MOMUS needs), `cold_sandbox_credentials()` returns 3 values, `histor-sandbox`
active, `histor-log-v2-log-1` healthy, histor.modelmarket.dev 200.
