# Country links from six projects, 17 December 2026 UTC

For the Tutu and Atli reports, keep these placements separate from [Japan](../japan-esim-2026-12-16/README.md). Every new destination can be reached directly from both the demo and at least one other project. Retained all Japan links and tags. Publication and checks ran from 09:23 to 09:26 UTC. No seller calls, orders or payment attempts were made by the click test.

| Placement | New destinations | Source |
|---|---|---|
| [Hosted shop](https://esim-shop.modelmarket.dev/c/fr) | Matching country in each of 12 destinations across five languages. The home pages also link to the directory. | shop-country, shop-home |
| [Operator Kit](https://esim.modelmarket.dev/) | USA, UK, UAE, directory | operator-kit |
| [HESTIA wholesale history](https://hestia.modelmarket.dev/agents/index.html#esim-prices) | France, Germany, Spain, directory. The retail example follows the wholesale 20 GB, 30 days query. | hestia |
| [Japanese article](https://qiita.com/qwezzy721/items/e1f5340d0a6ddb709e72) | South Korea and Thailand | qiita |
| [ARGUS](https://modelmarket.dev/blog/our-ai-agent-bought-an-esim-for-its-owner-then-got-the-money-back-every-step-is-on-chain/) and [DEV.to](https://dev.to/alexar76/our-ai-agent-bought-an-esim-for-its-owner-then-got-the-money-back-every-step-is-on-chain-16lo) | Turkey | blog-argus, devto-argus |
| [Seller tutorial](https://modelmarket.dev/blog/selling-esims-to-ai-agents-tried-on-a-laptop-in-32-seconds/) and [DEV.to](https://dev.to/alexar76/selling-esims-to-ai-agents-the-sellers-side-tried-on-a-laptop-in-32-seconds-560d) | Thailand and Indonesia | blog-kit, devto-kit |
| [Price history](https://modelmarket.dev/blog/wholesale-esim-prices-dont-drift-they-jump/) and [DEV.to](https://dev.to/alexar76/wholesale-esim-prices-dont-drift-they-jump-30-days-of-catalogue-copies-5f3e) | Italy and Portugal | blog-prices, devto-prices |
| [Supplier pilots](https://dev.to/alexar76/what-an-esim-checkout-and-a-paid-ocr-call-taught-us-about-agent-payments-36e7) | South Korea | devto-pilots |

## Reading the results

```sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < services/guides/count.py
```

Group browser rows by UTC day, section (destination slug), placement and event. Count views and Tutu or Atli clicks separately. The placement follows a reader through the directory and between country comparisons in the browser. Shared URLs can retain it. Repeated or unrecognised values are ignored. Japan keeps its own destinations tag. Seller links retain their [partner parameters](../services-search-2026-12-17/README.md). No user identifiers, free text or additional source labels go to the sellers. No unique visitor count or purchase attribution is implied. At 09:26 UTC only excluded checks appeared in the tagged rows.

## Verification

- Checked public HTML on 60 country pages, five shop home pages, five HESTIA catalogues and the Operator Kit. That check covered 100 links including Japan and the directory. The three blog articles and five external publications add another 21 including Japan. Together these contain 91 new country links and 11 new directory links. Localised versions count separately.
- [Shop](shop-country.png), [Kit](operator-kit.png), [HESTIA](hestia.png). The [Chromium test](check.cjs) followed one country link per project on a 390 px viewport. It intercepted the two outbound events per route and prevented navigation to sellers. Views were classified as excluded. All 19 destination and tool pages passed the browser suite. The three blog articles passed image and link checks at 390 and 1440 px. Five counter and matching tests and 65 shop tests passed.
- The [existing HESTIA catalogue snapshot mismatch](../services-2026-12-17/README.md) remains. 17 catalogue tests passed, including all five referral tests. Verified the same isolated paragraph change in the generated, checked-in and published catalogues without touching unrelated handler digests.
- Code 1680c4126. Checked all 30 blog files against the prior main build for the current release and nine scheduled releases through 11 January. No scheduling changes. [Factory hashes](factory-hashes.json) and [hearth hashes](hearth-hashes.json) list old and new SHA-256 values. Release kits on both hosts are in /root/mm-esim-sources-1680c4. Both health checks passed. Previous containers travel-esim-security-prev-1797499374414635597 and hestia-hestia-1-security-prev-1797499400995683840 are retained. Check for later changes before restoring.
- The public DEV.to and Qiita articles returned every expected URL. Original texts, edits and publication receipts live in ../PromoMaterials/devto/esim-countries-2026-12-17/ and ../PromoMaterials/qiita/esim-countries-2026-12-17/. IndexNow returned HTTP 200 for three updated blog URLs and the Operator Kit homepage. This is receipt only.
