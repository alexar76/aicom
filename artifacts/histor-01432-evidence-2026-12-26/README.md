# HISTOR change evidence in production · 26 December 2026 UTC

HISTOR v2 now serves [Formguide change 1049608](https://histor.modelmarket.dev/api/v1/changes/1049608/evidence).
The contract of `get_frontier` changed in `outputSchema.properties.frontier.description` while Formguide stayed at `1.0.0`.

## Rollout

- 12:14. Built `histor-log-v2:01432-evidence-20261226` (`sha256:f071259a6b2a1e063422402e66d9405ae4311a9f2d569ecc9c47f5f9d0f451db`) on `histor-new` from the exact running 0.14.31 image and the nine changed files in main `6148708ea`. The deployment kit compared the running files with [the previous manifest](previous.sha) and verified the candidate against [main](main.sha). The overlay also includes main's pending statistics, security feed, crawl and zero-count fixes in those files.
- 12:15. Recreated `histor-log-v2-log-1` only. Both checkpoint bodies name the same origin, size 537,511 and root. Health reported 0.14.32 on PostgreSQL. Subsequent public heads advanced and the off-host standby continued streaming. The frozen v1 container was healthy on its prior image. Nginx, the database containers, the sandbox images and the WebMCP deployment were outside this roll.
- 12:21. MOMUS rebound to the running production image after verifying the vendored WARDEN build. Its recorded image digest matches the production container.
- The host kit is `/root/histor-01432-evidence-20261226`. `bash roll.sh rollback` there restores the prior image and environment file, subject to the same active-work checks. The MOMUS binding follows the running v2 image.

## External CI and proof check

[`verify-formguide.py`](verify-formguide.py) used the old, verified Formguide snapshot for the reviewed lock and ran the checked-in WARDEN action step in an isolated local runner. Both Formguide and HISTOR were reached over public HTTPS. The action used the 0.44.0 build from `main`. The public npm release was 0.43.5. The 0.44.0 package follows the trusted publisher release in `docs/distribution/colleague-tasks.md` §239.

- WARDEN scanned one server, returned `TOOL_DEF_DRIFT` with exit `1`, and emitted the exact public evidence URL in [the CI summary](ci-summary.md) and [the structured report](ci-report.json).
- That URL returned HTTP 200. Both tool-set digests and the exact diff were recomputed from independently fetched snapshots. The signed continuity label links to the prior label, and both inclusions verified against the pinned production key at tree size 537,538. [Public response](public-evidence.json)
- The public signed head before switching (537,511) is an append-only prefix of the head used for verification (537,538). [Consistency proof](rollout-consistency.json)
