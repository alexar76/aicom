# ModelMarket pilot promotions · 18–22 December 2026

All times UTC. Two different guides tie both pilots to practical tasks. The blog is canonical. The DEV.to versions use the same content and their own referral labels. Separate Bluesky posts link directly to the tools.

| Pilot | ModelMarket blog | DEV.to | Bluesky at @alexar76.bsky.social |
| --- | --- | --- | --- |
| Speech is Cheap | 18 Dec 11:40 · [Podcast quote guide](https://modelmarket.dev/blog/get-a-transcription-quote-for-a-podcast-episode/) | 18 Dec 12:00 · [5296591](https://dev.to/alexar76/how-to-get-a-transcription-quote-for-a-podcast-episode-l2c) | 22 Dec 13:15 · expected record key 3n5b53ixbc22u |
| Tutu and Atli | 19 Dec 11:40 · [Japan eSIM data budget](https://modelmarket.dev/blog/will-one-gigabyte-last-a-week-in-japan/) | 19 Dec 12:00 · [5296594](https://dev.to/alexar76/will-1-gb-of-mobile-data-last-a-week-in-japan-1klk) | 20 Dec 12:45 · expected record key 3n542hzg4s2t5 |

## What was verified

- The blog and DEV.to had nine planned HISTOR articles and no queued article with either new pilot title. Their times and existing timer units stayed in place. The two new persistent blog timers are active on factory-vps. Their manifests compared updated paths against the previous main build for the live release and all nine existing future releases. The changes were staged with backups at `/root/modelmarket-pilot-blog-202612.a048ku`. The two new articles had no public HTML at verification time. Their cover and both versions of each figure returned HTTP 200.
- The [mobile and desktop review](layout-review.jpg) covered 390 and 1440 px, canonical URLs, partner links, cover and figure loading, and rendered code examples. The exact curl example returned HTTP 200 and audio/x-flac. The Python example printed 940 MB usage and 60 MB headroom. The seller-review checker found no outstanding submissions required for the two articles.
- DEV.to's author listing confirmed both future times, published covers, canonical URLs, referral links and the prose AI disclosures. Both public API lookups returned 404 before launch. The creation response recorded `not_disclosed` as requested by the owner. [Speech receipt](devto-podcast.json) · [Japan receipt](devto-japan.json).
- The Bluesky timers are active on admin-vps and act through DIOSCURI from `/root/modelmarket-pilot-bsky-202612.B71ses`. A preflight in the actual container checked the link facets, grapheme count, media and record keys. The scheduled job checks the fixed account DID and reads the planned record key before any write, then reads it back after publication. The blog's existing announcement relay remained enabled. The two new direct-to-tool posts are separate from that relay and run on different days from their articles.
- The article covers were created with the built-in ImageGen tool. The original artwork, prompt set, DEV.to packs and Bluesky copy live in the sibling PromoMaterials tree. The article figures have editable SVGs and full-resolution PNGs.

For reporting, use via `podcast-quote` and `japan-guide`, then break out the channel. The podcast run uses `blog-transcript`, `devto-transcript` and `bluesky`. Japan uses `blog-prices`, `devto-prices` and `bluesky`. Count the previous blog announcements separately from the direct tool posts. The Speech is Cheap Bluesky slot is 10 hours 45 minutes before the reporting cutoff at 00:00 UTC on 23 December.

## YouTube and search

The AI-Factory channel scheduled [Speech is Cheap](https://studio.youtube.com/video/2i9WV2YZGmM/edit) for 18 December at 13:00 UTC and [Japan eSIM](https://studio.youtube.com/video/MxKfB9e3rlo/edit) for 19:00 UTC the same day. Both horizontal videos finished processing and their English captions are serving. The description links carry `ch=youtube` with their respective pilot placement. The YouTube API declined the custom thumbnail uploads. The publication receipt and source media are in `PromoMaterials/youtube/modelmarket-pilots-2026-12-18/`.

The ten landing pages now link directly to the respective free calculators. The English titles describe the seven-day Japan comparison and the podcast quote. Verified all 165 public sitemap URLs for HTTP 200, canonical URL, six language alternates and absence of `noindex`. IndexNow accepted the ten changed URLs with HTTP 200 on 17 December. This verification covers crawlability and delivery to IndexNow. The live originals are in `/root/mm-pilot-seo-9efa332f5/original`. The six modules in the host's price generator match main.
