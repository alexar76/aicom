# esim-rails 0.5.2 for npm: built and checked 2026-12-26, not yet published

Built from a clean export (`git archive`) of `0ab63aa57` (`esim-kit`), Node 22.22.1, npm 10.9.4: `npm ci`, `npm test`,
`npm run build`, `npm pack`. What changed since npm 0.5.1 (2026-11-18): `esim-kit/CHANGELOG.md`, section 0.5.2.

The tarball is not in git (13.5 MB). It is kept at
`aicom/artifacts/npm-release-esim-rails-0.5.2-2026-12-26/aimarket-esim-rails-0.5.2.tgz` in the main checkout, with
`pack.json`; that folder ignores itself. `SHA256SUMS` here pins it. npm `shasum`
01bbdfee017c181657a7d9bdcda3c627de8e1613, 15,451 files, 68,546,658 bytes unpacked.

## Two faults found by these checks and fixed before the release

- **`npm install` of the package failed** with `Unable to resolve reference $ws`. `overrides` said `"ws": "$ws"`; npm cannot
  resolve that in a buyer's project when the package has bundled dependencies. It names 8.23.0 now (`f6123122d`).
- **The standalone seller check did not start:** its archive left out `src/trim.js` (`0ab63aa57`).

`rails/test/package.test.js` holds both.

## Checks run on this tarball

| Check | Result |
|---|---|
| `npm test`, `npm run build` in the clean export | 96 of 96; exit 0 |
| `npm install <tarball>` in an empty folder, npm 10 and npm 11 | exit 0; `npm audit`: 0 vulnerabilities; the five exports load; `esim-rails check https://modelmarket.dev/providers/esim`: "Conforms to esim.*@v1" |
| `npm run pack:check`, then an offline install of that archive | installs alone; the same answer from the same node |
| `npm publish <tarball> --access public --dry-run` | `+ @aimarket/esim-rails@0.5.2` |
| Unpacked, compared with 0.5.1 from npm | 24 own paths differ, as the changelog lists; bundled `node_modules`: only `ws` (8.21.0 to 8.23.0). `src` equals the commit's |
| Scan of the 52 files outside bundled `node_modules` | no address from `scripts/.mirror-forbidden-hosts`. The key and token patterns and the search for `.env`, `.pem`, `.key` ran on the build before the last fix, which changed only `scripts/pack-check.mjs`: nothing |
| A demo node started from the installed package | ran on that same earlier build: "Conforms to esim.*@v1" |
| GitHub mirror export (`audit_satellite_exports.py --satellite esim-kit`) | passed on `0ab63aa57` |

`npm ls` in a buyer's project calls `ws` invalid: viem pins 8.21.0 and the package bundles 8.23.0 on purpose
(GHSA-37g9-w4hg-h9qr, fixed in 8.23.0). It does not affect the install.

## State on 2026-12-26

- npm latest is 0.5.1. GitHub `alexar76/esim-operator-kit` was last synced on 2026-12-23 and holds 0.5.1.
- Our four eSIM containers run the money fixes since 26 December; the two faults above do not touch them.
- A real purchase and its refund went through on the same `src` files at 10:33 UTC: `artifacts/esim-live-purchase-2026-12-26/`.

Publishing and the mirror: `docs/distribution/colleague-tasks.md` §246.
