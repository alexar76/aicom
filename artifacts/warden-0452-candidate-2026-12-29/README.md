# WARDEN 0.45.2 candidate

Prepared on 29 December 2026 from local main commit `6de365df0`. Publication is on hold. The
31 December date in the changelog and citation is the earliest planned date under the three-day
release rule. If the date moves, update both files and rebuild the archive. MOMUS was not run and
the release gate was left in place. No tag or release was created.

The [release notes](../../scripts/release-notes/v0.45.2/warden.md) describe the packaging change.
[Candidate metadata](candidate.json) records the digests, exact versions and removed paths.
To check the local archive, run `shasum -a 256 -c tarball.sha256` in this directory.

## Verification

- Built the WARDEN directory from a clean Git export with the locked development dependencies.
  A second `npm pack` from the working tree produced the same bytes.
- The package contains 603 files and has zero runtime dependencies. The nine Open WebUI test
  files remain in the repository. No additional paths appeared relative to npm 0.45.1.
- All 109 compiled JavaScript files, both Python adapters, the decompressed malware list and
  ruleset 26 match npm 0.45.1. The source tree supplies its own README without the mirror notice
  and its MIT license credits AICOM (alexar76). The published 0.45.1 archive credits AI-Factory
  Project Contributors. The license terms are the same.
- TypeScript, release pins, release spacing and the generated pin page passed. All 2,979 WARDEN
  tests and 37 Canari tests passed. The local flow checks reported zero deliveries in 28 scenarios
  and four field regressions.
- Offline installation, library import and CLI help passed on Node 20, 22 and 24. The installed
  CLI ran the repository scan demo with one allowed server, one blocked and one intentionally
  missing. Its exit code was 1 as expected.
- The archive passed 18 Open WebUI setup tests against a local test server and 38 Python adapter
  tests. These checks use the repository tests against the extracted package.

## Held steps

The published version was 0.45.1 at preparation time. Its [Docker results](../../warden/docs/evidence/openwebui-published-2026-12-29/README.md)
belong to that version. When release work resumes, verify the release date and required quality
evidence before publication. After publication, compare the registry integrity with the approved
archive and run both repository checks with `--warden-version 0.45.2`.
