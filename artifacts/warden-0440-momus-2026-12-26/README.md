# WARDEN 0.44.0 candidate preparation — 26 December 2026

Release status: blocked. No npm publication, GitHub write, production rollout or new MOMUS receipt occurred in this attempt.

## Candidate

Source is local main commit `4ce82349212a35141076d6d9acf0c1b5d515ffb3`. The existing release archive was checked before extraction.

- npm archive SHA-256: `f9c42ec0413af22e1a59040ceca4fbcb23b46c910475006f040222656740be07`.
- Build digest computed from the archive's sorted `dist/*.js`: `e3646d730d576e75f662303373d527340a47de531971e36017c70d64931088e9`.
- Built image: `sha256:68df42f643e0d5b4eafad900e5f1b9b4adc33aaafd04a1e1fccc8f7897fd4d58`, tagged `histor:warden-0440-4ce823492` on the evaluator host.
- Remote context: `/root/warden-0440-4ce823492-20261226.goWf0p`.

The candidate replaces the scanner package and its source in the previous local evaluation image. This is an npm evaluation artifact, not a production HISTOR rollout. The current HISTOR image was not present on the evaluator host, so the first build attempt failed before building; the successful recipe uses the explicitly checked existing evaluation base. See `Dockerfile.candidate` and `candidate.json`.

## Evaluation and publication

The owner explicitly requested a full MOMUS evaluation and npm Trusted Publishing. The execution tool's automatic safety review rejected the MOMUS launch because the full campaign automatically generates and tests new WARDEN bypass candidates. The launch was not retried through another mechanism. A subsequent read-only systemd check returned `LoadState=not-found`, `ActiveState=inactive` for the intended unit.

The existing public candidate receipt still names run `20261226T151956`, status `failed`, build digest `0f4bcd78a46f7fae1df17d0b31b049591a2e4f03982bbb993bd59ca2c44581d8`. It does not cover this archive. The unchanged package release checker against the extracted archive returned `Release blocked: This exact WARDEN build has not passed`.

Public npm metadata still reports latest `0.43.5`. The GitHub API returned HTTP 404 for tag `v0.44.0`. The checked-in `publish-npm.yml` starts on a version-tag push. The workspace prohibition on GitHub writes remains in force. No readiness for publishing is asserted.
