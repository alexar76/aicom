# HISTOR for the web: put live on 25 December 2026

Owner's word: «Да, делаем». https://histor.modelmarket.dev/web/ . Code and method: `histor/webmcp/README.md`.

| Part | Where | What |
|---|---|---|
| Reader | my-vps, `histor-web-read.timer` 01:00 UTC | image `histor-web-reader:0.1.0`, gVisor, own fenced network, 2 cores, no key |
| Discovery | my-vps, `histor-web-discover.timer` 10:00 UTC | walks CrUX top 100k, adds sites to `/var/lib/histor-web-reader/state/found.txt` |
| Hand-over | `https://lottery.modelmarket.dev/webmcp-readings/` (retired lottery vhost, the rest still answers 410) | one file a day |
| Signer | histor-new, `histor-web-publish.timer` hourly at :20 | image `histor-web-signer:0.1.0` (= `histor-log-v2:01429-20261224`), no network; data `/var/lib/histor-web/book`, site `/var/www/histor-web` |
| Web | histor-new, `nginx-pq` | snippets `histor-web.conf`, `histor-web-headers.conf`; one include in the HISTOR server block; second sitemap line in robots.txt; section in llms.txt |
| Alert | skopos-vps | `histor_web_daily`: older than 32 h or under 90 % of the list read |

First day: 699 of 699 sites read, 08:02 to 09:18 UTC; 558 with tools (4,243), 555 confirmed by a second load and logged;
45 without tools, 48 refused, 26 robots.txt unreachable, 5 disallowed, 8 not found, 6 errors, 3 led elsewhere. Of the 344
sites that showed tools here or in the Mac's reading of the same morning, 336 had the same tool names.
Tree size 556, root `39d/0+zv6NmOUpNDMHtk53+G7bsMTytJhFCGYUudNF4=`. Root and signature were recomputed from outside with
separate code: both right.

Found on the way: Chromium 161 puts its own `modelContext` on `Document.prototype` for pages with an origin-trial token
(Shopify), over the first recorder; such shops looked as if they had no tools. The recorder now sits on the objects
themselves. The signer refuses a day on which more than 15 % (and at least 10) of the recorded sites lose their tools.

Way back: `/root/histor-nginx-before-web-20261225` and `/usr/local/sbin/histor-offhost-backup.before-web-20261225` on
histor-new, `/root/lottery-nginx-before-histor-web-20261225` on my-vps,
`/usr/local/lib/aicom-alert/ecosystem_alert.py.before-web-20261225` on skopos-vps.

Open: no outside witness signs this log yet; discovery has not run yet; the first off-host backup with this log's key is
the one of 26 December, 02:04 UTC. The live HISTOR nginx file differed from the repository's since the log v2 switch of
20 December; the repository took over the live file later the same day (sha256 7a4e4202...).
