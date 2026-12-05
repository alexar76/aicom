# Factory frontends rebuilt as slim images — factory-vps, 2026-12-05

Owner, 2026-12-05: «Да, пересобери» (after factory-vps reached 99 % disk; the frontend images were 10–15 GB each).

## Why they were 10–15 GB

`docker history` of the catalog image: about 60 layers from two months of in-place fixes, each `FROM <running image>`
plus one more layer. `npm ci` ran five times (600–780 MB each), the application was copied several times (743 MB,
900–1000 MB), and the base is the whole AI Factory image (Python venv 560 MB, Playwright browsers 554 MB, Docker CLI,
the full monorepo under `/app`). A file deleted or replaced in an upper layer still takes its space in the lower one.
What a frontend actually runs: `next start` in `/app/web/frontend` — `.next` 30 MB, `public` 15 MB, the rest of the
source ~3 MB, `node_modules` 455 MB.

## What was built

- `aicom-frontend-runtime:20261205` (`kit/Dockerfile.runtime`): `ubuntu:24.04` (the old base's OS), `curl` (the
  compose healthcheck calls it), the same Node binary (v22.23.4, copied from the running image), user 10001, and the
  `node_modules` tree — byte-equal across all ten running frontends (tree sha256 `d3b9abb02c4c72b2`). 895 MB.
- `aicom-frontend-slim:<site>-20261205` (`kit/Dockerfile.site.example`): the runtime plus that site's
  `/app/web/frontend` without `node_modules`, exported from the running container (so the three compose sites carry
  their mounted `.next` too), the same CMD, user, working directory and healthcheck. About 73 MB per site on top of
  the shared base. Ten sites ≈ 1.6 GB in all.
- Not carried over: `/app/data` (no `state` folder, so the frontend's data finder never used it; it also held a
  `secrets` folder unreadable even to root in the container), the Python venv, Playwright, the monorepo copy.

## Checks before switching

- Every site: the file tree of `/app/web/frontend` without `node_modules` (incl. `.next`) in the new image equals the
  running container's, sha256 over all files (10/10 EQUAL); `node_modules` equal by the same hash.
- Side by side (temporary container from the new image, the live container's environment, same network): `/`,
  `/robots.txt`, `/sitemap.xml` and one more page per site — same status, same length, same title. `sitemap.xml`
  differed at first (2,131 vs 5,869 bytes): the build-time prerender vs the live one regenerated from the backend; the
  route revalidates every 30 s, and after one request the new container served the same 33 entries.

## Rollout

- Seven sites outside compose (catalog, catalog-audit, catalog-shelves, collaboration-marketing, motion, visitor,
  owner-routing-v1): `kit/rollout_container.py` with the new `--keep-image-env` flag — the old images supplied most of
  the environment, so every value the process saw is kept on the container (82 or 15/16 names); health-checked with
  rollback. Same port, network, restart policy.
- Three compose sites (landing, modeldev, visitor-marketing; Codex's `/opt/aicom/factory-frontends/compose.yaml`):
  the `image:` line only (`compose.diff`; before: `/root/frontend-slim-20261205/compose.yaml.before`); their env files
  hold every variable the containers had; `docker compose up -d --no-deps` per service, waited for healthy.
- After each switch the page answered 200 with the same length as before. magic-ai-factory.com (desktop) and
  modeldev.modelmarket.dev (mobile) checked in a browser. No compose file, unit or script on the host names the old
  images.

## Disk

factory-vps: 99 % (2.0 GB free) at the start of the evening → 96 % after removing 12 unused images and 6 build
containers → 78 % after `docker builder prune -af` (35.8 GB of build cache, though `docker system df` called only
66 MB of it reclaimable) → 75 % (29 GB free) after switching and removing the old frontend images and the rollback
containers this rollout created (`cleanup.txt`).

## Codex's morning rollback containers (removed)

Ten rollback containers Codex created this morning (`aicom-frontend-*-security-prev-17964…`, status Created) held the
frontend images from before his Next.js 16.4.6 fix. The first attempt was refused by the session's safety classifier;
the owner then approved («Да, удали»). Removed with their ten images: disk 75 % → 57 % (49 GB free). Afterwards 43
containers running, none unhealthy, all ten frontends 200, alerter 150/151 (only pingblip's disk).

## Rollback

Per site: the previous images are gone. The slim image's files are byte-equal to what ran before; a change goes on as a
new site layer over `aicom-frontend-runtime:20261205`. Compose: restore
`compose.yaml.before` once an image it names exists again.
