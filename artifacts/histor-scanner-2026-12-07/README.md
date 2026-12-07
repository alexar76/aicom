# HISTOR's scanner sidecar to main (2026-12-07)

Owner, same morning as the 0.14.2 roll: «сканер обнови». The 0.14.2 roll (`../histor-0142-labelsat-2026-12-07/`)
carried the `histor/` package only; the scanner sidecar still ran `scanner/scan.mjs` 33089e30 while main had 9486d549
(eb90f3bf3, 2026-12-02: the ruleset dump carries the ruleset's `code` digest when the WARDEN package provides one). It
was the only scanner file that differed (`check-build.test.mjs` is a test and is not in the image).

| | image |
|---|---|
| live since 07:05:24 UTC | `histor-histor:scanner-20261207`, `sha256:f77dca4d…` = the 0.14.2 image with main's `scan.mjs` overlaid |
| rollback | `histor-histor:pre-scanner-20261207` = `sha256:2d1a072f…` (0.14.2 without it), `/root/histor-scanner-20261207/histor.sh rollback` |

## Checks

- Build: the production `scan.mjs` hash checked first; `node scan.mjs describe` and `scan` on one sample tool answer
  byte for byte the same in the old and the new image (the bundled package is still @aimarket/warden 0.39.0, which has
  no `code`, so nothing changes until the scanner's WARDEN is updated). Answers kept on the host next to `histor.sh`.
- The first switch attempt waited: a `remote` run was unfinished; the switch went through at 07:05:24 UTC.
- After the switch: health ok on Postgres, version 0.14.2, `labelsAt` answers, the container's `scan.mjs` is
  9486d549; public `/health` the same. MOMUS rebound to `sha256:f77dca4d…`.

The overlaid file is main's (`git show main:histor/scanner/scan.mjs`), so the kit keeps only `histor.sh`.
