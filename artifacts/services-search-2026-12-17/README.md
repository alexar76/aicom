# Service search rollout, 17 December 2026 UTC

## Pilot reporting

At 06:33 UTC both the [Japan comparison](https://modelmarket.dev/services/esim/japan) and Get a quote in the [homepage directory](https://modelmarket.dev/#external-directory) displayed USD 1.89 for Tutu, 1 GB for seven days. The [Tutu listing](https://tutuesim.com/en/esim/japan/) agreed. The previous day's launch quote was USD 3.49. Atli showed USD 4.99 with a 16 December 11:45 UTC timestamp. [Rendered comparison](japan-prices.png). Exclude operator quote references a8b6ff7913d1ee8d and 2b33d410adaadd33 in addition to the [earlier checks](../services-2026-12-17/README.md).

The new directory links to Japan with from=destinations. Count those views and subsequent Japan actions with the [existing pilot counter](../japan-esim-2026-12-16/count.py). At launch the other 12 countries used direct seller links. They have carried partner tags since the 07:20 UTC rollout below. Record those clicks separately. The podcast calculator uses from=podcast when opening the transcription tool. Only the first duration is passed via a fragment. A quote, a link click and a sale are separate events.

## Search coverage and measurements

The [services sitemap](https://modelmarket.dev/services/sitemap.xml) grew from 7 to 26 canonical pages. It adds the [country directory](https://modelmarket.dev/services/esim), 12 destinations with 119 dated retail offers and six browser tools. Selection was based on available comparable retail data. Search volume was not measured. [France on desktop](france.png) and [directory on mobile](destinations-mobile.png).

At 06:52 UTC all 26 public canonical URLs and declared Open Graph images loaded, including the transcription article’s JPEG. The sitemap matched the build, robots.txt listed it and the root key check passed. IndexNow returned HTTP 202 for a single submission of those 26 URLs. This confirms receipt only. No ranking or traffic gain has been measured.

Run the counter from the repository root.

```sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < services/guides/count.py
```

Compare browser rows by UTC day and landing page. Count recognised search referrers on views separately from unknown, external and internal sources. Browser privacy settings and the site's no-referrer policy can hide sources. Counts include repeat visits and may include undetected bots. Actions are aggregate counts per page. From 09:23 UTC on 17 December, [content placements](../esim-sources-2026-12-17/README.md) also carry a source label. They cannot be attributed to individual search visits. Keep excluded rows out of demand reports.

## Operations

The first rollout restored the previous configuration after an origin probe found the container could not see the host's /var/lib directory. The working release uses the existing read-only /var/www nginx mount. The original host-only snapshots are inert. Release backups on factory-vps are under /root/mm-organic-20261217 and /root/mm-organic-20261217-v2. Compared baseline hashes for 24 files and verified the 51 changed URL responses byte for byte before the first scheduled-service run. No change to the apex server block. Commits 5eab4c6f3, 67578e9e8 and f59394938.

The Python generator reads the [Atli catalogue](https://api.heyatli.com/explore/plans) and Tutu country Product offers. It checks matching allowances and validity and updates HTML atomically per destination. A failed fetch leaves the last dated page available. After 48 hours the browser stops recommending a lowest price. The mm-guide-prices.timer schedule is 02:15 and 14:15 UTC. The working directory is /opt/mm-guide-prices. The mm-guide-prices.sysusers definition is passed to systemd-sysusers on stdin to create a dedicated account without interactive login. Only the prices subdirectory is writable by the updater under the site root. The 06:53 UTC refresh under the dedicated account completed for all 12 countries. The served pages matched the refreshed files. Preserve newer live price snapshots on future deploys.

Local and public Chromium checks passed for navigation, prices, canonical links, file handling, duration and text tools. The new suite exercises widths of 320, 390, 768 and 1280 pixels. Test clicks to vendors are intercepted. The existing public guide suite requests an unpaid OCR quote for the synthetic sample. No order was placed.

```sh
python3 services/guides/test_search.py
python3 services/guides/build.py .tmp/organic/new
node services/guides/test.cjs .tmp/organic/new
node services/guides/explore.test.cjs .tmp/organic/new
node services/japan-esim/test.cjs
node transcription-landing/test.cjs
node services/guides/test.cjs .tmp/organic/new --live
node services/guides/explore.test.cjs .tmp/organic/new --live
```

## Destination links updated at 07:20 UTC

Commit dbd1f6feb adds referral=MODELMARKET on 60 Atli plans and src=aimarket on 59 Tutu plans. Tutu country source links carry the same source tag for first visits. Keep catalogue requests untagged. Only real Hub quotes receive mmq. Japan's links, quote service and counters are unchanged. Reconcile Tutu by country, package and quote ID where present. A shared source tag alone cannot identify a Japan order.

On a test visit to the French 1 GB, seven-day plan, Atli's app link forwarded the package ID and referral to the web store. The [rendered selection](atli-france.png) showed the code would apply at checkout. The price was localized to EUR. See [Atli’s referral guide](https://heyatli.com/blog/atli-affiliate-program/). Tutu returned the French page with the selected plan ID and source in the URL and listed the package at USD 2.69. Exclude these operator checks between 07:15 and 07:19 UTC on 17 December from demand estimates. No purchase was made. Tutu source tagging does not establish a commission agreement for the additional countries.

Verified 16 baseline file hashes and backed up the renderer, directory and 12 pages under /root/mm-esim-tags-dbd1f6feb/backup on factory-vps. The mm-guide-prices service completed a fresh run, the timer remained active and all 13 responses matched the served files. Keep the partner disclosure visible before the prices when updating the template.
