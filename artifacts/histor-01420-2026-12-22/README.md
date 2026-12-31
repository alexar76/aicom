# HISTOR 0.14.20 on log v2 (the live HISTOR), 2026-12-22

## What went live (04:02:43 UTC)

- The Chinese-readers page `/zh` and `GET /api/v1/servers?audience=zh` (`histor.audience`, main d949bf76f).
- English by default on the desk (main b6ac48320).
- MCP tool annotations (another session's 0.14.20, main 6c491045f, cb2501c0f).
- The landing page from main, which now carries the research navigation itself. nginx's `sub_filter` patterns for
  that navigation (`location = /` in the HISTOR site config) no longer match anything and stay inert. They can be
  removed later.

## How

- Kit: `v2.sh build|switch|rollback`, `payload/`, `live.sha`, `new.sha`. On the host it is in
  `/root/histor-01420-20261222/`.
- Image `histor-log-v2:01420-20261222` = `sha256:e921e404…`. It was built from the running
  `histor-histor:01419q-20261221` (`1c896c4e…`) with eight files from main.
- Before the build, the running container's seven files equalled main before these changes (`live.sha`). No other
  HISTOR package file differed between the running image and main.
- The switch waited for the 04:00 witness push. Health 0.14.20, checkpoint 204,803 → 204,803.

## Checked after the switch

- `/zh` answers 200 with `lang="zh-Hans"` and is listed in `sitemap-site.xml`.
- `audience=zh` lists Chinese servers first.
- The home page shows the research link once; `desk.js` no longer reads `navigator.language`.
- Remote polling shows no error.
- MOMUS is rebound to `e921e404…` (`scripts/ops/histor-momus/rebind.sh`, `HISTOR_CONTAINER=histor-log-v2-log-1`).

## Way back

`./v2.sh rollback` on the HISTOR host returns to `histor-histor:01419q-20261221`. After it, run the MOMUS rebind
again.
