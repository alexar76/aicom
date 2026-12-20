# CodeQL fixes of 2026-12-19: what is live

Owner: «выложи путеводители и магазин eSIM тоже». Source change: main `1916c166f` (aicom #516/#517, esim-operator-kit #26,
metis #3). ATLAS 0.5.3 has its own record in `artifacts/atlas-053-rollout-2026-12-19/`.

## Guides site (modelmarket.dev/services), live 21:10:10 UTC

- Two builds with `services/guides/build.py`: main just before the fix (`1916c166f^`) and main after it. They differ in
  exactly twelve files: `portal.js`, `portal.css`, `guides.js` and `{es,fr,ru,zh}-guides.js`, and `embed/esim.html` in
  the five languages. Nothing else in the build changed.
- All twelve served files in `/var/www/modelmarket-services` on factory-vps equalled the "before" build, so no other
  change was pending or overwritten. Each was replaced keeping its owner and mode; the served files now equal the new
  build (`sha256sum -c`). Originals, the new files and the checksum lists: `/root/mm-portal-codeql-1916c166f` on
  factory-vps.
- The price generator's copy of the page code (`/opt/mm-guide-prices`) differed in `portal.py`; installed with
  `services/guides/install_prices.sh factory-vps` from a clean export of main (previous files
  `/root/mm-guide-prices-prev-20261219-211031`). `--check` now reports the host equals main. No refresh was started by
  hand; the next timer run rewrites the country pages with the same code.
- Checked on the public site: the twelve URLs answer 200 and carry the new code. In the browser,
  `/services/embed/esim` has 14 options and 14 fixed links; at load only France is visible, after choosing Italy only
  `/services/esim/italy?from=widget` is.
- Undo: copy the files from `/root/mm-portal-codeql-1916c166f/original` back over `/var/www/modelmarket-services`
  after checking that the served files still match `release.sha256`; put the generator's `portal.py` back from
  `/root/mm-guide-prices-prev-20261219-211031`.

## eSIM store (esim.modelmarket.dev, container `travel-esim`): not rolled

- The container runs image `portal-e13398a4c:travel-esim` with `DEMO_MODE=1` (payments off). Seventeen of its source
  files differ from main, not only `store/src/app.js`: the CodeQL fixes of 2026-11-30 and 2026-12-01, the refund fixes
  of 2026-12-08 in `rails/src`, and `store/src/{orders,server}.js`, `payments/stripe.js`. The 12-17 portal release
  copied only its own files into this image.
- Main's `app.js` imports `express-rate-limit`, which is not installed in the image, and main's `package.json` also adds
  `ws` and overrides; so the fixed `app.js` cannot be copied alone. Bringing the store to main is a rebuild with new
  dependencies and the money-path changes of `rails/src`, left for the owner's decision.
- The fixed lines are not exploitable on the running store (its route regex admits only `[a-z]{2}` and
  `[A-Za-z0-9_-]{16}`), and the CodeQL alert closes from the mirror's source either way.

## Metis landing

Not part of this request; `metis/docs/landing/index.html` on skopos.modelmarket.dev is unchanged.
