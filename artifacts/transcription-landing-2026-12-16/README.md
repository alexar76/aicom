# Transcription landing, 16 December 2026 UTC

[Public page](https://modelmarket.dev/services/transcription) from main e97201386, mirrored to Gitea. The four source tags are blog-transcript (11-second sample), blog-buyers (two days of payments), blog-survey (100 sellers) and blog-sellers (three sellers).

## Release on factory-vps

- Compared the nginx site with main before rollout. Preserved the host's Certbot TLS and HTTP redirects, extra routes for emporion, symmartys, registry auth, funding and addon declarations, existing location order and comments. The main template's standalone HTTP listeners would conflict with the live Certbot redirect setup. Added only the same transcription include as in main. Site SHA-256 went from 4a91a970edc67feab302f19c982f6f0f0a27d37ed6a497b9bee2af7a821ba61a to 0f1f30235b41bd3b49c75e483eedcb602c2244dd872ac82f60e653610fccb73c. New snippet in /etc/nginx/snippets/transcription.conf and public files under /var/www/modelmarket-transcription/.
- Rebuilt four posts for each release date. All 40 previous HTML hashes matched the pre-change main render. Checked the new pages against the release manifest. The current blog release 20261214-225746 and nine timed releases from 18 December through 11 January keep their original directories, links and timers. No other articles, listings, feeds or publication schedules changed. Production manifest and rollback copies are in /root/mm-transcription-20261216/manifest and /root/mm-transcription-20261216/before. Restore article backups before removing the route, after checking for intervening edits.
- First immediate probe returned 404 and the nginx config rolled back before any blog edits. The retry waited for readiness, compared three HTTP responses byte for byte and verified all 40 articles. nginx -t passed with existing warnings for other vhosts.
- Seller review passed for 89 live articles. Browser tests at 320, 390 and 1440 px covered pricing, expiry, bad inputs, rate limiting, copying and event labels. All four links opened locally at 390 and 1440 px and on production at 390 px. The real sample played. cURL, Python and the form returned 0.01 USDC for 11 seconds. No purchase was made.

## Read the aggregate counts

Run from the repository root while the relevant nginx access logs are retained.

```sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 -' < artifacts/transcription-landing-2026-12-16/count.py
```

Compare browser events by UTC day and article. A view is an HTTP request with a source label. request_custom is an attempt for a non-sample URL. quoted_custom is the page confirming a valid quote. These are counts of events, with no visitor identity or cross-session tracking. Retries, shared URLs, browser caching and missing events can affect comparisons. No event proves payment. The initial check classified all operator visits, sample playback, quote request and quote success as excluded. The provider handles any later payments directly.
