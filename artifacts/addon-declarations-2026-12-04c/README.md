# Registry repository fields for MCPpedia, 2026-12-04 (owner «делай»)

MCPpedia (mcppedia.com, source github.com/BbekShr/MCPpedia) lists 13 of our servers with a trust score of
Registry 30 + License 10 + Maintenance 20 + Popularity 20 + Docs 10 + Security 10. It reads the license and the README
from the registry entry's `repository`. Its registry sync links registry entries to pages by name and then by
repository URL, and when two live entries share one repository it leaves the page with the first and skips the
second (`bots/sync-registry.ts`, "Skipped linking … already listed as …").

Before the change:

- symmartys: 52 (License 0, Docs 3). Its registry entry had no `repository`.
- WARDEN: 48, and HISTOR: 41, both with Registry 0 although `io.github.alexar76/warden` and `io.github.alexar76/histor` are
  active. `github.com/alexar76/warden` was the repository of two live entries, `io.github.alexar76/warden` and
  `dev.modelmarket/mcp-security`. For HISTOR, nothing in the public data explains the missing link.

The full table is in PromoMaterials/outreach/outside-signals-2026-12-04.md, section «MCPpedia».

## Published

| entry | version | change | statement (addon-declaration/0.2) | contract |
|---|---|---|---|---|
| dev.modelmarket/mcp-security | 1.0.4 | `repository` dropped | `sha256:dbaf6b10…80e2`, issued 07:02:28Z | `npl6E5gZ…` (= 1.0.3) |
| dev.modelmarket/symmartys | 1.0.6 | `repository` github.com/alexar76/symmartys (MIT) | `sha256:aeda3d29…17e9`, issued 07:04:57Z | `1QefinvqT7…` (= 1.0.5, SYMMARTYS 0.6.1) |

Neither tool list changed. HISTOR checks a statement against the listing's version, so each new version has its own
statement. Both were signed on the apex host (key.pem stays there), checked with HISTOR's verifier (`valid`) and
served byte-for-byte equal under `/.well-known/addon-declaration/…/by-hash/`. `mcp-publisher validate` reported
them valid, and they were published from `/opt/mcp-registry/entries-20261204c/security/` and
`/opt/mcp-registry/entries-20261204-mm/symmartys/`. The registry reads both back as latest and active.
`deploy/mcp-registry/{security,symmartys}/server.json` equal what was published.

- `kit/build.py`: the mcp-security part, with `work/`.
- `kit/build_sym106.py`: the symmartys part, with `work-sym106/`.
- `sign.sh` and `serve.sh` take `WORKDIR`, `REMOTE` and `OUTDIR`. The symmartys part ran with `WORKDIR=work-sym106`,
  `REMOTE=/root/addon-declarations-20261204-mm` and `OUTDIR=out-sym106`.

## Overlap with another session

The session rolling SYMMARTYS 0.6.1 published symmartys and emporion 1.0.5 at about 07:00Z, a few minutes before
this. symmartys was first prepared here as 1.0.5. When the door's live contract differed from 1.0.4, it was left out,
and the session confirmed it had published 1.0.5. The repository therefore went into 1.0.6, on top of 1.0.5 (main
`46fd4ba1b`).

Both sessions used the remote work dir `/root/addon-declarations-20261204c` and the entries dir
`/opt/mcp-registry/entries-20261204c`. The runs did not overlap: their signing had finished and cleaned up at about
07:00Z, mine started at 07:03Z. Their nginx backup in that dir was kept, since serve.sh copies only when none exists.
The entries dir holds their `emporion/` and `symmartys/` (1.0.5) beside my `security/`. Their local kit is
`artifacts/addon-declarations-2026-12-04-sym061`.

## To check

- **MCPpedia** syncs the registry and computes scores in daily GitHub Actions. On its next run, symmartys should get
  License 10 and probably Docs +4 (about 52 → 62–66).
  - Whether WARDEN gains Registry 22 depends on their stored link. If it stays 0, the cause is on their side; the owner
    can use «Claim this server» (GitHub sign-in).
  - HISTOR is unchanged by this.
- **HISTOR** `/declared` should show mcp-security 1.0.4 and symmartys 1.0.6 as declared after its mirror sync. The
  mirror now applies new entries right after it stores them.

## Rollback

A later version that restores the field: copy the previous server.json (git history of `deploy/mcp-registry/`), bump
`version`, make a statement for it with this kit, and publish. Nothing is deleted from the registry.
