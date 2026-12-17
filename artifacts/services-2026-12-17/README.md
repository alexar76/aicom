# Service guides and Japan eSIM referrals, 17 December 2026 UTC

## Pilot reporting

The [Japan comparison](https://modelmarket.dev/services/esim/japan) now receives labelled links from four additional properties. The five placements were followed in Chromium. The comparison opened with each source intact. Browser automation intercepted the two provider calls in these navigation tests. Links disclose the potential Atli commission. No customer visit or payment is implied by these tests.

| Source | Placement |
| --- | --- |
| qiita | [Japanese Tutu pilot article](https://qiita.com/qwezzy721/items/e1f5340d0a6ddb709e72), dated addition on 17 December. Original 28 November text retained. |
| shop-home | [Hosted demo home](https://esim-shop.modelmarket.dev/) below the search field |
| shop-jp | [Japan offers](https://esim-shop.modelmarket.dev/c/jp) above the filters |
| operator-kit | [eSIM operator kit](https://esim.modelmarket.dev/) below the initial actions |
| hestia | [HESTIA wholesale history](https://hestia.modelmarket.dev/agents/index.html#esim-prices) after the request example |
| travel | [Seven-day data calculator](https://modelmarket.dev/services/travel) |
| services | [Tools directory](https://modelmarket.dev/services) quick link |

Operator Kit, shop and HESTIA use the same five site languages. Shop CTAs are restricted to our own public demo origin. No other country pages, operator deployments, payment methods or checkout settings were changed. Qiita backups, exact text and receipt are in ../PromoMaterials/qiita/japan-esim-referral-2026-12-17/.

The travel calculator check and direct operator recheck generated Tutu references f2ae3cc41e9d8e33 and d0aafa91b92af9c5. Exclude both from demand and order reconciliation. On 17 December at 06:00 UTC, the API and [Tutu plan page](https://tutuesim.com/en/esim/japan/) both showed USD 1.89 for 1 GB over seven days. The Atli snapshot from 16 December at 11:45 UTC showed USD 4.99. The difference was USD 3.10. These are timestamped observations. The seller controls checkout. The pilot link keeps the agreed JP-1-7 and mmq parameters. The Tutu site's public product markup used SKU JP-JC063. Reconcile orders with the partner before drawing conclusions about purchases.

The 06:00 UTC count on 17 December showed only excluded test views for the new placements. The price requests on landing load are automatic. Count plan clicks separately. Check the [original pilot note](../japan-esim-2026-12-16/README.md) for attribution limits.

## Service directory

[Directory screenshot](live-directory.png) · [OCR sample](live-ocr.png)

- Travel uses the visitor's historical mobile usage and extra allowance. One week is seven days and the plan limit is 1,000 MB.
- [Audio](https://modelmarket.dev/services/audio) reads local file metadata via a blob URL. Only a bounded duration in seconds goes to the existing quote form via the fragment. The estimate uses the same five-minute rounding. The clip and filename stay local.
- [Documents](https://modelmarket.dev/services/documents) shows the recorded [Agent402 example](../agent402-pdf-info-pilot-2026-12-10/result.json) and a [synthetic HALOWERK test](../halowerk-ocr-pilot-2026-11-26/modelmarket-result.json). A button requests a quote only for the bundled sample. The UI checks the PDF digest, page count, recipient, currency, network and cost before display.
- [Research](https://modelmarket.dev/services/research) builds a Tavily quote command and a source note locally. Users can run the request themselves. No automatic external search. A quote alone does not establish successful paid delivery.
- Verified unsigned HTTP 402 responses from Agent402, HALOWERK and Tavily on 17 December. The respective Base offers were 1,000, 6,000 and 10,000 USDC atomic units. No payment signatures or purchase requests sent. The OCR quote was also checked in live Chromium.

Read on the server while logs are retained. The scripts return aggregates by UTC day. Source labels and events count requests, not unique visitors. The two provider landing counters retain separate article and guide labels. The service counter measures guide loads and fixed actions. No form values are sent to the event route.

```sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < artifacts/japan-esim-2026-12-16/count.py
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < artifacts/transcription-landing-2026-12-16/count.py
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < services/guides/count.py
```

## Verification and release

- Main 9b9603f2e. The 60 shop tests passed. Old and new hashes in [factory manifest](factory-hashes.json) and [hearth manifest](hearth-hashes.json). Only store pages, translations and CSS were overlaid on the running security image. This includes main's sample banner and payment review/refund translations. Unrelated app, dependency and server changes were outside this UI release. On both hosts the kit is /root/jp-refs-20261217. Both replacements retained runtime settings and passed health and file checks. The previous containers are travel-esim-security-prev-1797486533887522911 on factory-vps and hestia-hestia-1-security-prev-1797486575082253265 on competing-lab. Rollback snapshots are under /root/security-rollbacks. Verify current versions and ownership before any rollback.
- HESTIA had a pre-existing generated catalogue discrepancy. Reproduced the exact snapshot test failure in a clean archive of 2c9abeb4c. The generator produces 34 entries including dynamis-check and market-translate. The checked-in and published catalogues contain 32. The public package-check digest matches the provider roster, while main has a different package-check digest and wording for WARDEN. Replacing the complete catalogue would change unrelated published attestations. Kept each baseline, updated the generator and verified that the only edit in each of the five local, generated and production HTML pages is the same localized paragraph. All 17 other catalogue checks passed, including five tests of the new links. The 32 published handler digests matched their roster entries. No agent code, ledger, runner or public digest changed.
- Main 7ea774fae. Build with `python3 services/guides/build.py .tmp/guides-release`, then `node services/guides/test.cjs .tmp/guides-release` to test and generate preview cards. The guide, Japan and transcription browser suites passed. Verified 320, 390, 768, 920 and 1280 px locally and 390 and 1280 in production for the guides. Live checks verified the six-second local file handoff, OCR price, source note, redirects, seven-entry sitemap and robots entry.
- On factory-vps the static kit is /root/market-guides-20261217, with backups in before. nginx passed configuration checks, then served all 18 new assets and three updated landing files byte for byte. Site SHA-256 went from 31d63278acd531718e537f03b613c55fdeec97dd8cba0492470309f2972637f1 to ee12d1f92e3bfbf59fa6cefa86f97d0201e49297108b5877839ff259f7388599. Compared the host configuration with main. Preserved Certbot TLS, redirects, existing route order and host-specific emporion, symmartys, registry auth, funding and addon declaration routes. Only the new include and robots sitemap were needed. Keep the existing landing pages available when rolling back the directory.
