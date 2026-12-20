# eSIM search demand: 24 more country comparisons, 2026-12-20

Owner, on the Search Console export of that day: «eSIM — единственное место, где виден спрос, до которого мы не
дотягиваемся … давай дотянемся». Times are UTC.

## What the data said

Search Console, web search, 20 October to 18 December (the owner's export, kept in
`PromoMaterials/outreach/search-console-2026-12-20/`):

- 209 visible queries about eSIM, 640 impressions, no click, average position 36.
- They land on the demo shop: `esim-shop.modelmarket.dev/c/<country>` in five languages, 112 pages with impressions,
  91 countries (`demand-by-country.tsv`). The shop is a demo: prices are live, payment is off, so a person who wants
  to buy has nowhere to go from there.
- A price comparison with links to two sellers (Tutu and Atli) existed for 14 countries only.

The size is small and stays small: 774 impressions in two months on all country pages together. First place for all of
them would be a few clicks a day. What this change buys is that the person who does come finds a page where buying is
possible.

## What was added (main 0d0bba180)

- **24 countries**, each with a comparison page in en, ru, es, fr, zh (120 pages): India, Saudi Arabia, Pakistan,
  Rwanda, Bhutan, Timor-Leste, Dominica, Tajikistan, South Africa, Guinea-Bissau, Morocco, French Guiana, Hungary,
  Malawi, Martinique, Canada, Azerbaijan, Kazakhstan, Mozambique, Hong Kong, Vietnam, Argentina, Peru, China.
  Chosen by impressions, and only where the generator's own rule holds on live data: both sellers publish a
  1 GB / 7 day plan and at least three sizes (`seller-coverage.tsv`; New Caledonia, Gambia, Ethiopia and Russia fail it).
- Each country has an example trip, a tip, and its lines in four more languages (`services/guides/prices.py`,
  `catalogue.py`).
- Tutu writes some plan codes with an encoded `@`. The generator refused them, which kept India, Bhutan and Timor-Leste
  out; it now keeps the code decoded and encodes it again in every link.
- **Titles and first lines** of every country page, old and new, name the country and its lowest 1 GB price, in each
  language: «eSIM Руанда: цены и сравнение тарифов», «Руанда: eSIM от $5.49 за 1 ГБ на 7 дней…».
- **The demo shop** links each of these countries to its comparison, in the page's language
  (`esim-kit/store/src/pages.js`). An operator's own store is unchanged.
- Routes in nginx, the page counter, the funnel and the sitemap know the new pages; the sitemap went from 166 to 286
  addresses.

## Checks before rollout

17 unit tests; a build of all 286 pages with the structured-data check; both browser suites over the built site
(every page and language at 360 px, four widths for the calculators); the shop's 65 tests.

## Rollout on the apex host, 18:04–18:11

| Step | What | Kept for rollback |
|---|---|---|
| 1 | Price generator: `services/guides/install_prices.sh factory-vps` | `/root/mm-guide-prices-prev-20261220-180454` |
| 2 | One run of `mm-guide-prices.service`: 37 countries and Japan written, five plans each | the previous pages were regenerated, not kept |
| 3 | nginx routes (`snippets/service-guides.conf`), `nginx -t`, reload at 18:06:30. The host file equalled main before the change | `/root/nginx-backups/service-guides.conf.20261220-180625-before-esim24` |
| 4 | 20 static pages (directories, home pages, embeds, Japan in four languages, sitemap); they differed from the build only in the destination lists | `/root/mm-portal-esim24-0d0bba180/original` |
| 5 | Demo shop: overlay image `travel-esim:esim24-links-20261220` (`sha256:50b72b37…`) on the running image, one file changed; swapped 18:09:49–18:10:26 | container `travel-esim-security-prev-1797790190715960310`, image `portal-e13398a4c:travel-esim` |
| 6 | Funnel script on the host | `/root/aicom-funnel-prev-20261220-181113.py` |
| 7 | IndexNow: 413 addresses of modelmarket.dev, answered 200 | — |

The shop's running `pages.js` equalled main before this change, so the overlay carries these five lines and nothing
else. The shop's other files stay as they ran: 17 files are behind main by an earlier decision of the owner
(«Пока не надо», 19 December), and this rollout does not touch them.

## Checked after

- All 120 new pages from outside: 200, own canonical address, at least six seller links, no noindex.
- `/services`, `/services/esim` and their language editions list 38 countries; the sitemap has 286 addresses.
- Shop: `/ru/c/rw` links to `/services/ru/esim/rwanda?from=shop-country`, `/zh/c/dm` to the Chinese Dominica page;
  `/c/gb` as before; `/c/br` (no comparison) has no link; home, kit pages, robots and sitemap answer as before; the
  container is healthy with no restarts and no error lines.

## Not done

- **The eSIM door for agents** (`/tools/mcp/esim`) still answers for 14 countries. Its tool description lists the
  countries, so adding them changes the signed tool definition and the registry entry.
- Search Console: nothing was requested there; Google will read the sitemap. Positions can only be judged in a few
  weeks, from the same export.
- The demo shop's own titles still end in «· demo» and its pages for countries without a comparison still lead nowhere.
- Countries with demand and no page: New Caledonia and Gambia (Tutu has no 1 GB / 7 days), Russia (Tutu has no page).

## Rollback

Shop: `cd /root/esim-shop-links-20261220 && python3 rollout_container.py travel-esim --image portal-e13398a4c:travel-esim
--health http://127.0.0.1:9497/robots.txt`. Static pages: copy `/root/mm-portal-esim24-0d0bba180/original` over
`/var/www/modelmarket-services`. Routes: put the snippet backup back, `docker exec nginx-pq nginx -t`, reload.
Generator: copy the files of step 1's folder back to `/opt/mm-guide-prices`; the new countries' files in `prices/`
then stop being refreshed and can stay.
