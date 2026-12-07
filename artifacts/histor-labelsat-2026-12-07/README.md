# HISTOR labelsAt in production, 2026-12-07

Owner: «разберись, почему labelsAt нет на проде» → «выкатывай».

## Why it was missing

`labelsAt` in `/api/v1/servers/<id>?at=<time>` went into main on 2026-12-06 at 18:40 UTC (46a6ce805). Twenty minutes
later the vet402 release (`artifacts/histor-vet402-rollout-2026-12-06`) built HISTOR's image from the running one and
overlaid only its own three files. The release record did not say that `app.py` in main held another change, so
`labelsAt` never went live. Our mail of 7 December to Staford says HISTOR "now also returns labelsAt". The AMEP binding
(draft.5) and `pair_in_label.py --server --at` depend on it. A rule against this now stands in AGENTS.md, "Finished
work goes to main": before a roll, compare the running files with main, and either include main's unreleased changes
or name them in the record.

## What this roll carries: main's histor package (0.14.2)

Running files compared with main on 2026-12-07 at about 04:30 UTC. Every file that differed goes in, so HISTOR runs
main:

| file | change |
|---|---|
| `histor/app.py`, `histor/store.py` | `labelsAt` (46a6ce805): `Store.labels_around`, and `?at=` returns `atOrBefore` / `after` labels |
| `histor/digest_xcheck.py` | peer cross-checks prefer HISTOR reads in the peer's MCP revision (2022de733, 12-05) |
| `histor/__main__.py`, `histor/sarif_export.py` (new) | `histor sarif npm:<name>\|pypi:<name>` CLI (a0a75e3c8, 12-05). Not used by the server |
| `histor/__init__.py` | version 0.13.1 → 0.14.2 (7c4034f90) |
| `scanner/scan.mjs` | prints the ruleset's `code` field when WARDEN provides one (eb90f3bf3, 12-02). The installed WARDEN has none, so the output is unchanged until WARDEN 0.43.0 |

Docs and all other files in `/app` already equalled main.

Tests on main before the build: the whole HISTOR suite, 1,860 passed, 380 skipped, 0 failed. The Postgres half of the
suite was skipped because the Mac has no database (`HISTOR_TEST_DATABASE_URL` unset). The switch's `verify.py` covers
that gap: it asks the live Postgres for `labelsAt`, and `histor.sh` puts the previous image back if the check fails.

## Kit

Files are in this folder; on the HISTOR host they are in `/root/histor-labelsat-20261207`. `histor.sh` was adapted from
the vet402 release.

- `build` checks the six running hashes and that `sarif_export.py` is absent. It checks the kit's own hashes
  (`files.sha256`), tags the running image `histor-histor:pre-labelsat-20261207`, and builds
  `histor-histor:labelsat-20261207` FROM it with the seven files. Inside the build, the imports must succeed and the
  version must be 0.14.2. The built image's file hashes are then checked against the kit's. Image
  `sha256:fa243b2ed2ca54a22f16409064efb9632647fc91837203483b5a846a892d24b8`.
- `switch` refuses while a run is unfinished, or while witness-push or peers are active (exit 75). Then:
  - it swaps the image with compose (`--no-deps --no-build`);
  - `verify.py histor` checks that the label and the pinned proof of the vet402 release are byte-identical, that
    change 266802 keeps its delivery link, and that `?at=` for `ccbc458711f6a91d` at 2026-12-06T12:00:00Z answers
    `labelsAt` with observation and continuity labels on the right side of the time;
  - `verify.py installed` runs inside the container;
  - it checks health.
  If anything fails, it restores the previous image.
- `rollback`: `cd /root/histor-labelsat-20261207 && ./histor.sh rollback`.

## Switch: made by another session, not by this kit

This kit never switched HISTOR. From 04:38 to 06:11 UTC its `switch` was retried every five minutes and refused
each time with exit 75 (the crawl, then the remote run, unfinished). Meanwhile the session "impact +" built its own
kit, `/root/histor-0142-labelsat-20261207` on the HISTOR host, and switched production at 06:14 UTC: image
`histor-histor:0142-labelsat-20261207` = `sha256:2d1a072f380e058d79721c3460d4837f48b3447549387f7957cd7aecb8ac3eb6`,
container created 06:13:55, started 06:14:17, healthy. Its previous image is the same as this kit's
(`histor-histor:pre-0142-labelsat-20261207` = `8d65b7c8…`). The 20th try (06:16) ended with exit 1 and no output,
before any change: the container it found was already the other session's.

Checked on 2026-12-07 at about 06:20–06:35 UTC:

- The six `histor/` files running in production (`__init__`, `__main__`, `app`, `digest_xcheck`, `store`,
  `sarif_export`) have the same sha256 as this kit's `files.sha256` and as `main`. Version 0.14.2, `labels_around`
  present.
- **Left out of the other session's roll: `scanner/scan.mjs`.** Production still runs `33089e30…`; `main` has
  `9486d549…` (eb90f3bf3, prints the ruleset's `code` field). The installed WARDEN has no such field, so the output is
  the same. It goes in with the HISTOR roll that brings WARDEN 0.43.0, which is the release that makes it matter.
- MOMUS (admin-vps, `/var/lib/momus-quality/live-image.json`) is bound to `2d1a072f…`, the live image.
- Public `https://histor.modelmarket.dev/api/v1/servers/ccbc458711f6a91d?at=2026-12-06T12:00:00Z`: `labelsAt.atOrBefore`
  is the continuity label `urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a` (pass, observed 2026-12-06T06:18:50Z, leaf
  4311238); `after` is empty because HISTOR has not read this server since. At `2026-12-05T12:00:00Z` both sides are
  filled: the read of 2026-12-02T01:32:40Z (leaf 3978116) before, the read of 2026-12-06T06:18:50Z after.
- `pair_in_label.py --server ccbc458711f6a91d --at 2026-12-06T12:00:00Z proje_getir 076cccdf… 3fd38dc4…` (Python 3.9.6)
  exits 0: "the pair is its row in the labelled set", label profile revision 1.3.0. At `2026-12-05T12:00:00Z` it exits 2:
  that label is MTL/1.2 and names no extras digest.

The candidate image of this kit, `histor-histor:labelsat-20261207` (`fa243b2e…`), was never run and stays on the host
untouched; removing it is the owner's call. Rollback of the live switch belongs to the other session's kit
(`/root/histor-0142-labelsat-20261207/histor.sh`); the previous image is `8d65b7c8…` in either case.
