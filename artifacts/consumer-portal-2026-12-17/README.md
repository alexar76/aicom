# ModelMarket consumer tools · 17 December 2026 UTC

[Public directory](https://modelmarket.dev/services) · [Russian edition](https://modelmarket.dev/services/ru) · [Embeds](https://modelmarket.dev/services/widgets) · [Sitemap](https://modelmarket.dev/services/sitemap.xml)

## What is live

The static site has 33 canonical pages in each of en, ru, es, fr and zh. Each page links to the same task in all five languages. The two additional iframe endpoints in each language are noindex. No input from a selected document, search, pasted URL, time list or calculation goes into the portal event labels. OCR initially downloads an English model and engine. The file stays local. A separate sample quote sends the fixed example via the existing HALOWERK path. The transcription form explains the separate public URL step. The server continues to serve the original English Japan and transcription applications at their exact paths.

The 10:01 UTC price refresh succeeded for 13 destinations. There were 129 linked offers in each edition, or 645 links altogether. The Netherlands added five Tutu and five Atli plans. These are catalogue entries, not purchases. Japan still uses its own live two-seller quote flow. Timers refresh the other countries at 02:15 and 14:15 UTC. IndexNow accepted the 165 sitemap entries with HTTP 200. This is a submission receipt only.

## Deployment and rollback

- Main e13398a4c on factory-vps. The previous 26-page release was rebuilt from 2d3c84a64 and compared with deployed HTML and assets. Only the time of the price refresh was normalized. The source hashes of the running applications, the price generator, the nginx snippet and the 30 changed blog files across ten releases were checked. The preflight covered the updated WARDEN 0.43.5 image. The release checked 278 static and support files, with 92 existing paths. Original copies, checksums and the release script are in /root/mm-portal-e13398a4c. Both nginx configurations passed validation. Existing HTTP/2 deprecation warnings remain. All 30 article and index changes include the scheduled blog releases.
- Fresh images started from the running image of each service. Only the selected files from main were copied. The release used the container rollout guard with no environment removals. travel-esim, argus-web-public-web-1, okx-a2mcp, modelmarket-hub and the sole namespace borrower themis were healthy after rollout. The apex hub was swapped after the payout job finished, with a SQLite copy in /root/hub-backups/modelmarket-hub-pre-portal-e13398a4c-20261217T100419Z.db. Previous containers and the guard snapshots in /root/security-rollbacks remain available. No database migration or price change was made.
- Main 7cab44ec3. Verified all ten live JavaScript hashes against the first release before replacing them. Originals are in /root/mm-portal-7cab44ec3/original. On a slow connection the first model download exceeded the initial test budget of 35 seconds. The UI now identifies engine, model and recognition phases. A fresh public run read the sample identifier MM-2046 and total 24.50 USD.
- Main 48bf497e6. The five School homepages were rebuilt from the prior generator and matched the live files exactly. The new build includes contextual links and clamps an early animation timestamp to prevent a negative node index. METIS HTML on skopos.modelmarket.dev and inside metis-nginx matched each other. Main also had pending canonical and Open Graph metadata, revised model-provider text and the help overlay. The full page from main was deployed, including those changes. The five School originals on factory-vps and the METIS original on its host are in the matching /root/mm-portal-48bf497e6-edu/original and /root/mm-portal-48bf497e6-metis/original directories. The local browser exercises covered language switches, the help panel and expanded mobile chat.
- If rollback is needed, use the stored originals after checking current hashes. Restore the previous nginx rules and price generator together with the prior site, test both nginx configurations and reload both servers. Restore the matched hub and borrower via the container guard. Preserve scheduled articles, backups and any later changes.

## Checks and reporting

[Public checks](checks.txt) · [Desktop](ru-desktop.png) · [Mobile](ru-mobile.png)

Run from the repository root with Node 22.22.1, the workspace Playwright and Chromium, and Python 3.9 or later.

~~~sh
npm ci --prefix services/guides --ignore-scripts
python3 services/guides/build.py .tmp/portal-check/site
(cd services/guides && python3 -m unittest test_search)
node services/guides/test.cjs .tmp/portal-check/site
node services/guides/explore.test.cjs .tmp/portal-check/site
node services/guides/portal.test.cjs .tmp/portal-check/site
~~~

Append --live to the browser checks for the public site. The suite intercepts quote traffic, including Japan. The sample receipt and PDF were processed on the device. Additional checks passed for the Japan and transcription landing pages, 23 School tests, 65 shop tests, 127 tools tests, 11 ARGUS tests, 29 hub browser unit tests and 60 hub Python checks with one skip.

The read-only log aggregator in services/guides/count.py ran on factory-vps at about 10:18 UTC. The UTC day so far included 40 view records and one Agent402 action classified as browser activity. The view records included two marked youtube and two marked bluesky. The sample starts before the rollout, includes the prior portal and can contain previews or QA. No inference about unique people, uplift or sales is supported. Excluded requests numbered 818. Use a matched time window and separate seller-confirmed results. Japan and transcription have their own counters in the corresponding 16 December folders. The Speech is Cheap reporting cutoff remains 23 December at 00:00 UTC. No pilot extension has been agreed.

Four DEV.to edits, Telegram, Bluesky and YouTube receipts and creative materials live under the corresponding consumer-portal-2026-12-17 folders in the sibling PromoMaterials tree. Pinterest requires an authenticated publisher profile. Travel publisher inserts and partner outreach drafts remain unsent.
