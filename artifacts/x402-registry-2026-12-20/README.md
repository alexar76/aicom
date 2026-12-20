# dev.modelmarket/x402-jobs 1.0.1: statement for the door with check_carrier (2026-12-20)

The paid-jobs door `https://modelmarket.dev/tools/mcp/x402` gained `check_carrier` (Ni Biashara pilot, rolled 09:41
UTC, `artifacts/nibiashara-carrier-door-2026-12-20/`). Its signed 1.0.0 statement of 2026-12-19 declares one tool, so
the live door stopped matching it. Kit copied from `../esim-registry-2026-12-19` (prepare → sign.sh → assemble →
serve.sh install → publish).

## Done

- Statement (addon-declaration/0.2) read from the live door, issued 2026-12-20T10:07:32Z (apex clock), 180 days.
  Two tools; contract `sha256-EWHiIkRGL+NaIBp57nWwbw30c8JjCqjOWiS/rLGQC4I=`, extras
  `sha256-meE2srCWYPVm+w4M8WGKfzBeFxfm83GcJotCfL0eqsc=`; HISTOR's `/check` computes the same contract. Signed on
  factory-vps (key.pem matched the published record), `valid` by HISTOR's verifier,
  hash `sha256:87dccf73b9b206d4da390dcf5144455750023ce2177381cfe18b6c89b5d72890`.
- Served at `https://modelmarket.dev/.well-known/addon-declaration/dev.modelmarket/x402-jobs/by-hash/87dccf73….json`
  (200, application/json, byte-identical). The 1.0.0 statement (`d0836e3d….json`) stays served. nginx unchanged (the
  location existed; `nginx -t` passed, reload).
- Manifest `deploy/mcp-registry/x402/server.json` 1.0.1: title and description name carrier checks (97 characters);
  with the pointer in `decl-out/server-json/x402/server.json`. Staged on factory-vps as
  `/opt/mcp-registry/entries-20261220-x402/x402/server.json`; `mcp-publisher validate`: valid.

## Not done: publication (owner's yes or the colleague)

On factory-vps, as in `deploy/mcp-registry/README.md`: `cd /opt/mcp-registry`, log in with `--domain modelmarket.dev`
from key.pem, then `HOME=/opt/mcp-registry ./mcp-publisher publish entries-20261220-x402/x402/server.json`. Read back:
`https://registry.modelcontextprotocol.io/v0/servers?search=dev.modelmarket/x402-jobs` → 1.0.1 isLatest with the
pointer above. Until then the registry's latest (1.0.0) declares one tool while the door serves two; HISTOR will show
the door as not matching its statement.
