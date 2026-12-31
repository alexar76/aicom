# aicom-products: lock files without the advisories · 25 December 2026 UTC

The "npm dependency security" job of `alexar76/aicom-products` is red on `main` for two product front-ends.
The products are not in the monorepo, so the corrected files are kept here for the mirror.

Source: `products/<id>/frontend/package.json` and `package-lock.json` as they were on `main` of the public
repository on 25 December 2026, read without signing in.

| Product | Before (`npm audit --package-lock-only`) | Change | After |
|---|---|---|---|
| `prod-bdb1634806de` | 5: vite 6.4.5 (critical), axios, parse5 with jsdom (high), semver (moderate) | lock: vite 6.4.6, axios 1.23.0, semver 6.3.2; `package.json`: `jsdom` `^24.0.0` → `^29.1.1`, which brings parse5 8.1.1 | 0 |
| `prod-e1a3b0abf16a` | 2: vite 6.4.5 (critical), semver (moderate) | lock only: vite 6.4.6, semver 6.3.2 | 0 |

How they were made: `npm audit fix --package-lock-only --ignore-scripts` in a copy holding only the two files;
for the first product also `npm install --package-lock-only --ignore-scripts -D jsdom@^29.1.1`, because parse5 7
has no corrected release and jsdom 24 does not accept parse5 8. No package script ran and nothing was installed.

Not checked: the products' own tests and builds. Their sources are not here; the repository's CI runs them on
the push. jsdom is a test dependency only (the unit tests' DOM); jsdom 29 needs Node 20.19, 22.13 or 24.

Files:

- `prod-bdb1634806de/frontend/package.json`, `package-lock.json`
- `prod-e1a3b0abf16a/frontend/package-lock.json` (its `package.json` is unchanged)
