# Japan eSIM comparison, 16 December 2026

Include [the public comparison](https://modelmarket.dev/services/esim/japan) in both pilot reports. At launch Tutu returned USD 3.49 at 12:18 UTC and Atli USD 4.99 at 11:45 UTC for Japan, 1 GB total, seven days. The difference was USD 1.50. Coverage, activation and refund terms can vary. Atli's price may be cached for up to 24 hours. The page hides a Tutu quote after 15 minutes as a local freshness limit. Each provider controls the final price.

[Desktop check](live.png) · [Mobile check](live-mobile.png) · [Earlier Tutu repair](../tutu-plan-page-2026-12-16/README.md)

## Price update and search traffic

The [17 December check and screenshot](../services-search-2026-12-17/README.md) show Tutu at USD 1.89 for 1 GB over seven days, down USD 1.60 from launch. Include this observation and the new destinations source in both pilot reports. Exclude the two additional operator quote IDs listed there. Keep the 12 other destinations separate from Japan.

## Sources

Each article has one tagged link and discloses the potential Atli commission. Blog and DEV.to links use the respective blog- and devto- prefixes. DEV.to backups, diffs and publication receipts live under ../PromoMaterials/devto/japan-esim-referrals-2026-12-16/.

| Suffix | ModelMarket | DEV.to |
| --- | --- | --- |
| kit | [Seller walkthrough](https://modelmarket.dev/blog/selling-esims-to-ai-agents-tried-on-a-laptop-in-32-seconds/) | [Seller walkthrough](https://dev.to/alexar76/selling-esims-to-ai-agents-the-sellers-side-tried-on-a-laptop-in-32-seconds-560d) |
| prices | [Wholesale prices](https://modelmarket.dev/blog/wholesale-esim-prices-dont-drift-they-jump/) | [Wholesale prices](https://dev.to/alexar76/wholesale-esim-prices-dont-drift-they-jump-30-days-of-catalogue-copies-5f3e) |
| argus | [Agent purchase](https://modelmarket.dev/blog/our-ai-agent-bought-an-esim-for-its-owner-then-got-the-money-back-every-step-is-on-chain/) | [Agent purchase](https://dev.to/alexar76/our-ai-agent-bought-an-esim-for-its-owner-then-got-the-money-back-every-step-is-on-chain-16lo) |
| pilots | — | [Two pilots](https://dev.to/alexar76/what-an-esim-checkout-and-a-paid-ocr-call-taught-us-about-agent-payments-36e7) |

## Measurement

Read the aggregate totals while the relevant nginx access logs are retained.

```sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < artifacts/japan-esim-2026-12-16/count.py
```

For each UTC day, use browser rows only. Report views by source, automatic requests separately from manual refresh requests, successful price displays (ready), failed checks (unavailable), and clicks on each plan button (outbound). Compare outbound events per view by source. Shared links, caching, repeated clicks, missing events and unidentified bots can affect this ratio. FAQ links to generic country pages are outside this metric. There is no visitor deduplication. The first run excluded all operator checks.

Automatic requests from the new comparison are also visible in raw hub quote totals. Keep them separate from indications of purchase intent. Reconcile Tutu orders via src=aimarket and the mmq value in the seller export. Atli's MODELMARKET code is shared across placements. Report only orders the providers confirm and avoid attributing orders to a specific article without matching evidence. No purchases made in these tests. Exclude Tutu references 323c43d5ece8c299, a30bca35abf63761, 9723b5a856c214dd, dceea47ec3913c48 and 1b846c319bf910b2.

## Production record

- Local main 5b7426d5f. Compared factory-vps nginx with the previous main. Kept Certbot TLS and redirects, emporion, symmartys, registry auth, funding, addon declarations and route order. The template's generic HTTP listeners would conflict with the live redirect configuration. Only the new include was applied to the live site. SHA-256 changed from 0f1f30235b41bd3b49c75e483eedcb602c2244dd872ac82f60e653610fccb73c to 31d63278acd531718e537f03b613c55fdeec97dd8cba0492470309f2972637f1. New files under /var/www/modelmarket-japan-esim and /etc/nginx/snippets/japan-esim.conf.
- All 30 pre-change HTML hashes matched main 6030a0519 rendered for the active blog and nine timed releases through 11 January. Verified [old and new hashes](manifest) before switching and the new files after installation. No changes to timers, symlinks or unrelated pages. Backups and release kit on factory-vps in /root/mm-japan-esim-20261216. For rollback, check for intervening edits and restore referring articles before reverting the include. Keep the route available for any remaining public links.
- nginx -t passed. Verified four served assets byte for byte. Seller review passed for 89 live articles. Run `node services/japan-esim/test.cjs` for offline Chromium fixtures at five widths including equal/reversed prices, one or both failures, mismatched and expired plans, refresh, outbound events and source filtering. Followed all three blog links locally at 390 and 1440 px, then on production. Both linked plan pages returned 200. Verified each DEV.to public HTML page and anonymous article API response contained the correct link once.

## 17 December update

[New referral placements, source labels, exclusions and price checks](../services-2026-12-17/README.md). Include the Qiita, demo shop, Operator Kit, HESTIA and travel guide counts in both pilot reports.
