# Independent check of the vite 8.3.8 update in 16 npm trees — 2026-12-17

Owner: «Проверь после коммита». All times are UTC.

## What was checked

Commit `1ecb626bb` in main ("Dependabot GHSA-p4f5-76q4-ffq7: vite 8.3.5/8.3.6 -> 8.3.8 in 16 npm trees") was made by
another agent while this session was about to do the same work; this session changed none of these files. The check
is of that commit as it stands.

## Read from the commit

- 16 `package-lock.json` and 13 `package.json`. In the 13 trees where `vite` is a direct development dependency the
  range became `^8.3.8`; in `hephaestus`, `aimarket-sdks/typescript` and `web/frontend`, where it comes in only through
  `vitest`, only the lock changed.
- Every lock: `vite` 8.3.8, `rolldown` 1.2.19. No package outside the development and optional sets was added, and
  no major version moved. `postcss` went to 8.5.35 in the trees that had 8.5.31 (the WARDEN lock of the same day holds
  8.5.32).
- After it, no lock in main outside `artifacts/` holds a `vite` between 8.3.0 and 8.3.6.

## Run

gVisor container (`--runtime=runsc`, image `histor-node:22`) on the sandbox host; trees from `git archive 1ecb626bb`.
For each tree: `npm ci --ignore-scripts`, then its own `build`, `typecheck` and unit tests where it has them
(`run.sh`). Results: `results.tsv`, `vitest-summaries.txt`.

| Tree | install | build | typecheck | unit tests |
|---|---|---|---|---|
| `ai-service-mesh/frontend` | ok | ok | | |
| `aimarket-hub/hephaestus/studio` | ok | **fails before and after** | | |
| `aimarket-sdks/typescript` | ok | ok | | 75 of 75 |
| `alien-monitor/frontend` | ok | ok | | 295 of 295 |
| `apps/pulse-terminal` | ok | ok | | 7 of 7 |
| `cite-desks/emberline/frontend` | ok | ok | | 19 of 19 |
| `gaia/frontend` | ok | ok | ok | |
| `hephaestus` | ok | | | 100 of 100 |
| `hephaestus/studio` | ok | ok | | |
| `logos/frontend` | ok | ok | | |
| `momus/frontend` | ok | ok | ok | |
| `oracles/frontend` | ok | ok | ok | |
| `oracles/oracles/platon/frontend` | ok | ok | | 8 of 8 |
| `platon/frontend` | ok | ok | | 8 of 8 |
| `signal-hunt/frontend` | ok | ok | | |
| `web/frontend` | ok | not run | ok | 74 of 74 |

Three trees failed in the first pass, and failed the same way with the `package.json` and lock of the parent commit:

- `aimarket-hub/hephaestus/studio`: `src/main.tsx` imports `./App`, and the folder in the repository holds only
  `main.tsx`. Not caused by this change; the commit message says the same.
- `aimarket-sdks/typescript` and `web/frontend`: their tests read files outside the tree (`aimarket-sdks/test-vectors`,
  `config/pipeline_flow.json`), which the first export left out. With those files added, both pass on the new files
  and on the old ones (second pass).

`npm audit` on the 16 committed locks (`npm-audit.txt`): no critical or high entry. `cite-desks/emberline/frontend`
and `web/frontend` keep one moderate entry (`semver`), which their previous locks had as well.

## Not checked

- `next build` of `web/frontend`: it does not use `vite`, and its `prebuild` copies files from outside the folder.
- Playwright tests of `web/frontend`, coverage runs, anything on macOS.
- No frontend was rebuilt or rolled out for this: `vite` is a build and test tool, and the alert is about a
  development server reachable from the network.
- Whether Dependabot closed the alerts: that needs the mirrors of the affected repositories.

The sandbox folder and container on the host were removed after the run.

## Afterwards: the tree that could not build was removed

Owner, the same day: «надо чтобы не падала… разберись», then «ну удали её». `aimarket-hub/hephaestus/studio` was six
files from the first studio commit of 21 August (`index.html`, `package.json`, the lock, `tsconfig.json`,
`vite.config.ts`, `src/main.tsx`): the configuration of the studio without `App` or any other source, and with an
alias to a `../src` that the hub folder never had. It never built. Nothing used it: the production hub image builds
the studio from `hephaestus/studio` at the repository root (`aimarket-hub/Dockerfile`), and the standalone hub image
builds no studio. It went to the public hub mirror, where the hub's "studio is not built" page told people to run the
build in exactly that folder. The folder is removed, and that page now says where the studio's source is
(`studio` in `alexar76/hephaestus`). Hub tests `test_page_chrome.py` and `test_studio_run.py`: 50 passed;
`tests/test_npm_security_coverage.py` and `tests/test_satellite_local_exports.py`: 31 passed. The hub mirror loses the
folder at its next sync; the wording reaches a running hub with its next roll.
