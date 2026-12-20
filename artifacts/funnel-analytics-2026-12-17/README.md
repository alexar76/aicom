# Entry channel through to the seller · 17 December 2026 UTC

Live since 17 December 2026, 18:03:39 UTC: another session rolled main 2ff4bae8b, which contains this change, together with its two placement labels ([its record](../modelmarket-pilot-placements-2026-12-17/README.md)). The daily summary for the outside-signals digest is installed since 18:23–18:27 UTC. The numbers in the first section were read before the audience split described under “Who the browser rows were”; read that section before quoting any of them.

## What was lost

A visitor arrives with one label, for example `/services/audio/interview-transcription?from=pinterest`. The interview calculator links to the price page as `/services/transcription?from=interview`. Two things dropped `pinterest` at that link:

1. `portal.js` added the label only to links that had no query. The calculator's link already had `?from=interview`.
2. On the English pages `guides.js` runs before `portal.js` and sets the link's hash. That leaves an absolute URL in the `href` attribute, and `portal.js` looked for attributes that start with `/services`, so it skipped the link altogether.

The price page then asked Speech is Cheap for a quote as `from=interview`, and its own list of labels did not contain `pinterest` at all: a pin that pointed straight at the price page was counted as `other`. The same happened on the way from the travel calculator and the directory to the Japan page (`from=travel`, `from=destinations`), and after a language switch on the English Japan and transcription pages, which did not load `portal.js`.

The production log shows the size of it. [Run of 17 December, 17:47 UTC](baseline-20261216-20261217.txt), browser rows, price page of Speech is Cheap:

| UTC day | with a channel | from our own calculators, channel unknown | no label |
|---|---|---|---|
| 16 December | 9 | 0 | 4 |
| 17 December | 11 | 33 | 11 |

The 33 views of 17 December came through `from=audio` (12), `from=podcast` (11), `from=interview` (9) and `from=services` (1). The log cannot say which outside link started them.

## Who the browser rows were

The first version of the report called every request with a browser-like user agent from an address that is not ours `browser`. Two checks on the same log (read-only, counts only) showed what that held for 16–17 December:

- Of 43 such visitors to the Speech is Cheap price page, 3 loaded the page's script, 37 made one request and were gone in under five seconds, and none asked for a price.
- Ten visitors drew pages at all. Four of them opened 10, 60, 99 and 138 different pages in the day. Three used a phone Chrome user agent from outside addresses; the fourth came from the address this work was done from, which is not in the host's list of own addresses. A visit like that starts from one labelled link and, because the pages now carry the label on, shows it on every page it opens.

`funnel.py` now keeps both groups out of the totals: `no-script` (loaded no page script or style that day and sent no page event) and `sweep` (drew ten or more different pages that day). [The same two days by the new rule](by-audience-20261216-20261217.txt): 11 browser page views, two of them labelled `youtube`, two of the price page, and no step at any seller; 280 page views without scripts, 460 in sweeps, 1,768 excluded. The 33 calculator views in the table above were almost all fetches of that kind. The defect was real; the traffic it had affected by then was not people. The one opened Tutu link and the one opened Agent402 link named below were in sweeps as well.

## Labels that crawlers carried

Owner, 17 December: fix the labels that robots spread. The pages put the label on every link as soon as they loaded. A crawler that runs scripts reads the links without touching the page, so it took the label of the one link it had come by to every page it opened: the three outside sweeps of 16–17 December are 297 page views that read as `bluesky` and `youtube` traffic.

`portal.js` now tags the links on the first trusted pointer, touch or key event, and a link followed with neither as it opens. An event made by a script does not count. The page's own events (`/services/event`, the price request) carry the channel as before, because a page reports them only when someone uses it.

- Main c3de6bb96. Live since 17 December 18:49:11 UTC: one file, `/var/www/modelmarket-services/portal.js`. It equalled the previous main (bd488d54…) before the change and equals main (dd89f2e8…) after. The previous file and both checksum lists are in `/root/mm-portal-labels-on-action-c3de6bb96` on factory-vps; to undo, put `original/portal.js` back after checking that the served file still matches `release.txt`.
- On the public site, 18:49 UTC, in English, Russian and Chinese: five pages opened with `?from=pinterest` had no label in any link; after one real key press 17 links of the interview calculator carried `ch=pinterest`; a real click on the calculator's link, with no key press before it, led to `?from=interview&ch=pinterest` and the price request carried the channel. Seller calls and events were answered locally.
- The five browser suites passed on a build of main (165 pages; in five languages: links untagged at load, a faked key press and click that change nothing, then a real key press).
- A crawler that clicks through a page with real input events still gets the label. The `sweep` audience of the report stays as the second line for that.
- A visitor's browser keeps the old script for up to five minutes after the roll.

## A way in for a person on the price page

Owner, 17 December: give the price page a way in for a person. The form asks for a public URL of the recording and ends in a payment request for an x402 client; someone who came from a pin with a file on a phone can do neither. Speech is Cheap's own site has two things for that person (read there on 17 December 2026): a [free page](https://speechischeap.com/free-transcription/) for clips of six seconds to three minutes, up to 10 MiB, from a URL, a file or the microphone, with no account or card; and a [pay-as-you-go plan](https://speechischeap.com/pricing/) at $0.002 per audio minute, where checkout takes a payment method and gives an API key.

The price page now names both below the form, in English, Russian, Spanish, French and Chinese: “No public link or wallet?”, the free page for a clip, the plan for a whole recording, the provider's terms and the date of the check. The links are the two fixed addresses with no label of ours, and the page sends no referrer. A click is logged as `action=outbound&kind=free` or `kind=pricing`; `funnel.py` counts it as a handoff with the detail `outbound-free` or `outbound-pricing`.

- Main cfd01eae6. Live since 17 December 18:53:38 UTC: twelve files on factory-vps (the English page, script and style, the four translated pages and scripts, and the copy of `funnel.py` the daily summary runs). Each equalled the previous main before the roll and equals main after it; the previous files and both checksum lists are in `/root/mm-price-page-person-cfd01eae6`.
- On the public site, in all five languages at 390 px: the block is visible, the page is no wider than the screen, both links keep their fixed addresses and each click sent its event with `from=interview&ch=pinterest`. The clicks were stopped before leaving the page and the events answered locally. Both of the provider's pages answered 200.
- Speech is Cheap counts pilot purchases by a header on the x402 quote. A person who goes to its site by these links is not counted there as ours; only our own log has the click. Whether the provider wants a mark on such visits is a question for the closeout mail.
- The plan's price and the free page's limits are the provider's and can change; the text carries the date it was checked.
- Terms, 19:26 UTC (main 80ae0cced, the four translated pages; previous files in `/root/mm-price-page-terms-80ae0cced`). The block was compared with `docs/localization-glossary.md` and with the portal's own strings. Six wordings changed: wallet is «cartera (wallet)» and «portefeuille (wallet)» as in the glossary (the Spanish said «monedero»); a clip is «clips» in Spanish as on the interview calculator; “no account” is «без регистрации», «sin registrarte», «无需注册» as on the portal's first page; the Russian price is «0,002 доллара»; the Chinese date label is «核对时间». The glossary has no row for pay-as-you-go, API key or clip; those follow the nearest rows (тариф, clave / clé / 密钥) and the portal's usage.
- Russian «поставщик», 19:32 UTC (main 0ea2815e5; seventeen files, the Russian pages of the free tools and `ru-guides.js`; previous files in `/root/mm-portal-ru-provider-0ea2815e5`). Three strings said «продавец» where the English has provider; they now follow the glossary. The eSIM pages keep «продавец», where the English says seller. One string is left as it was: the note on the Japan page says provider in English and «у продавца» in Russian, next to lines about sellers; it is the English word that is out of step there.
- The price generator's own copy of the page code, 19:52 UTC (main, `services/guides/install_prices.sh`). `mm-guide-prices` rewrites the 65 country pages at 02:15 and 14:15 UTC from `/opt/mm-guide-prices`, which still held `catalogue.py`, `explore.py` and `portal.py` of the 10:00 release. None of the strings changed today is on those pages, so nothing had gone back yet; a later change to a text that is there would have, at the next refresh. The script compares the host with a checkout (`--check`) or installs the checkout's six modules, keeping the previous files and checking first that the code loads under the service's account. A unit test keeps the list of modules equal to what `prices.py` loads. After the install the host equals main, and one refresh started by hand at 19:53 UTC finished without an error and rewrote all 65 pages: against a build of main, 60 differ only in the time of the check and 5 in prices as well. Previous files: `/root/mm-guide-prices-prev-20261217-195226`; a first run stopped at its own load check before changing anything (the service's account cannot read a folder under `/root`) and left a second copy in `/root/mm-guide-prices-prev-20261217-195158`.
- The check is a command, not an alarm: nothing on the host knows what main holds. A release that changes `catalogue.py`, `explore.py`, `messages.py`, `pilots.py`, `portal.py` or `prices.py` ends with `services/guides/install_prices.sh --check factory-vps`.
- The portal's Chinese calls a provider 服务商 throughout; the glossary has 提供方. Not changed.

## Channels by the kind of buyer (owner, 18 December)

The first whole day with labels, 17 December: 12 browser page views, 2 of them labelled `youtube`, none from the eight pins, Bluesky or Telegram, and no step at any seller. The mechanics work; reach is what is missing, and part of it was aimed at the wrong buyer.

| Buyer | What they can buy today | Where they are | Lead them to |
|---|---|---|---|
| A person with a card | an eSIM at Tutu or Atli | Pinterest, Telegram, travel pages and newsletters, the sellers' own sites, search | the country pages and the Japan comparison; the free tools as a way in |
| Someone who builds or runs an agent, with a wallet | a transcription at Speech is Cheap, OCR at HALOWERK, PDF facts at Agent402, all paid over x402 | DEV.to, the blog, Bluesky, X, the AI-Factory YouTube channel, MCP registries and catalogues, `llms.txt`, the sellers' developer docs | the x402 door (`/tools/mcp/x402`), the price page with its request for an x402 client, the worked article |

A person from a pin cannot finish an x402 purchase, and an agent developer does not need a data planner. Five of the eight pins of 17 December lead to tools whose seller takes x402 only; the tools are still worth a visit, and the price page now tells such a visitor what Speech is Cheap offers without a wallet. New consumer posts go to eSIM; the paid x402 jobs are promoted where builders look.

Where a builder can find the transcription today (checked 18 December, 03:55 UTC):

- The x402 door lists `transcribe_audio` with its price and limits, the `/tools/mcp` page names it, and the hub's catalogue has the entry `speech-is-cheap-transcription`.
- The official MCP registry has four of our doors (`coding-agents`, `domains`, `emporion`, `mcp-security`) and not this one. There is no manifest for it under `deploy/mcp-registry/`; an entry there also needs the signed statement of the door's tool list that the other doors carry, and the publish is made with the owner's sign-in.
- `https://modelmarket.dev/llms.txt` names the four x402 checks and the list of direct provider offers, and says nothing of transcription or of the x402 door. The file ships inside the hub package, so a line there goes out with a hub release.

Neither gap is closed here.

## What changed

- The entry channel is one known label. An outside link carries it in `from`. Our own links carry it in `ch` and keep their own `from` as the last step: `/services/transcription?from=interview&ch=pinterest#duration=3600`. A link that had no query gets both, `?from=pinterest&ch=pinterest`, so the older counters read it as before.
- `services/guides/portal.js` reads `ch`, then `from`, and tags every link to a portal page by its resolved address. Links inside a page (`#faq`) and links to files stay as they are. The English Japan and transcription pages now load it too.
- `transcription-landing/app.js` and `services/japan-esim/app.js` send `ch` with their events and with the price request (`/tools/mcp/x402?via=transcription&from=interview&kind=custom&ch=pinterest`). The label is a query parameter of our own URL and ends in the nginx access log. It is not in the request body, the quote, the payment request or any seller link, and the hub and the door do not read it.
- One list of 45 channel labels replaces five lists that had drifted apart (`school` and `metis` were counted but not carried, `pinterest` was unknown to the transcription page). Each separately deployed script keeps its copy; `test_funnel.py` compares them. `explore.js` no longer keeps a list: it reads the channel that `portal.js` checked, which also gives the free tools outside the travel section a channel on their English pages.
- No cookie, no storage, no identifier. A label that is not in the list, or is given twice, is dropped.

## One report for all sellers

[services/guides/funnel.py](../../services/guides/funnel.py) reads the nginx access log once and prints counts by UTC day, audience, entry channel, way to the page, area, seller, stage and detail, then two totals for browser rows.

~~~sh
ssh -o BatchMode=yes factory-vps 'nice -n 15 python3 - 2026-12-17 2026-12-22' < services/guides/funnel.py
~~~

The arguments are the first and the last UTC day; without them the report starts on 16 December.

| Stage | Speech is Cheap | Tutu, Atli | HALOWERK | Agent402, Tavily, Laso |
|---|---|---|---|---|
| `view` | calculators and audio tools | planner, directory | document tools | document, research and budget tools |
| `offer` | price page | Japan and 13 country pages | | |
| `price_request` | quote asked, sample or own link | Japan: `auto` on page load, `refresh` by the visitor | | |
| `price_shown` | valid quote on the page | Japan price shown | sample quote shown | |
| `handoff` | payment request copied | seller link opened | link opened | link opened |

`via` is `entry` for the outside link itself, a step label (`interview`, `audio`, `podcast`, `services`, `travel`, `destinations`, `prepaid`) for a link from our own page, and `nav` for any other link between our pages.

Limits to keep next to any number from it:

- A count is a count of requests. It names no visitor and joins no sessions; reloads, shared links and cached pages move it. No row proves a payment. Paid jobs are the seller's to report.
- `browser` means a browser-like user agent from an address that is not ours that drew the page and opened fewer than ten different pages that day. The address this work is done from is not in the host's list of own addresses, so our own clicks in an ordinary browser count.
- Until the pages are deployed, the log has no `ch`. In those rows `entry` also covers moves between our pages, because the old script copied the label into `from`, and every visit through a calculator has channel `-`.
- Japan asks both sellers for a price whenever the page opens. The totals show those under `auto`, apart from `asked`.
- The page events of `/services/event` carry the channel and no step, so their `via` is `-`.
- Language and referrer are not in this report. `services/guides/count.py` still prints them for the portal pages and now reads `ch` as well. The two December 16 scripts in `artifacts/transcription-landing-2026-12-16` and `artifacts/japan-esim-2026-12-16` are unchanged and read `from` only; a label they do not know is `other` there.

In the run of 17 December the browser rows for 16–17 December hold no visitor's quote request to Speech is Cheap, one opened Tutu link from the Japan page and one opened Agent402 link. Eight `pinterest` rows, one for each published pin's page, are all in the excluded audience.

## Daily summary for the outside-signals digest

The ten December 18 video descriptions identify the video with `utm_content`. The report accepts only the listed YouTube label on its corresponding landing page, then applies the same browser and crawler split as the rest of the portal. The daily digest shows one count for each video that drove browser page loads. Those loads are already included in the channel totals. The extra rows contain no addresses, uploaded file data or full URLs. They measure opens of the marked link, including repeats.

Owner, 17 December: a daily line by channel and seller. It rides the path the referrer summary already uses (`multica/signals-watch/`, times UTC):

| Host | What | Since |
|---|---|---|
| factory-vps | `aicom-funnel.timer` 07:25 → `funnel.py --yesterday --json /var/www/aicom-referrers/funnel.json`; nginx `/.aicom/funnel.json` for the collector's host only | 17 December 18:23 |
| attested | `collect.py` reads it at 07:40 into section 4 of the facts (`SIGNALS_FUNNEL_URL` in the unit) | 18:26 |
| attested, Multica | task text of the autopilot «Внешние сигналы» (08:10) sends section 4 as its own short message every day | 18:27 |

- Installed from main 531e4c9fc with `multica/signals-watch/install_funnel.sh factory-vps`. The first run took 3.4 s of CPU and wrote the summary for 16 December. The summary answers 200 to attested and 403 to the Mac; `/`, `/services`, `/services/transcription`, `/blog/` and `/ai-market/v2/health` answered 200 after the nginx reload, and `nginx -t` passed with the warnings it had before.
- attested ran the collector of 3 December (c5b212efa). Main had one more change to it that was never installed, the script reading of a86b0dace (9 December); it went in with this roll. A trial run of the new file on a copy of the state gave the same integrations section as the morning's facts, word for word, and rendered section 4. The real state and the morning's facts were not touched. The installed `collect.py` and unit equal main (2f90032a…, a99ec1d4…); the task text in Multica equals `instructions.ru.md` without its final newline (a317d228…, was d2b43194…).
- Not seen yet: the first scheduled chain, 18 December 07:25, 07:40 and 08:10 UTC.
- Undo. factory-vps: `systemctl disable --now aicom-funnel.timer`, put back `/root/nginx-backups/aicom-referrers.conf.20261217-182337-before-funnel`, `nginx -t && systemctl reload nginx`. attested: the previous `collect.py`, unit and task text are in `/root/aicom-signals-prev-20261217/`; the trial copy is in `/root/aicom-signals-next-20261217/`.
- The alerter had four open alerts when this was installed, all about disks (oracle, competing-lab, attested, pingblip). attested was at 94 %; this roll adds a few kilobytes there.

## Checks

Node 22.22.1, Python 3.9.6, the workspace Playwright; the site was built with `python3 services/guides/build.py .tmp/portal-check/site`.

| Check | Result |
|---|---|
| `python3 -m unittest test_search test_funnel` in `services/guides` | 13 passed (10 before the audience split) |
| `python3 -m unittest multica/signals-watch/test_collect.py multica/signals-watch/test_referrers.py` | 25 passed |
| `node services/guides/portal.test.cjs .tmp/portal-check/site` | 165 pages; the Pinterest route in en, ru, es, fr, zh |
| `node services/guides/explore.test.cjs .tmp/portal-check/site` | passed |
| `node services/guides/test.cjs .tmp/portal-check/site` | passed |
| `node transcription-landing/test.cjs` | passed; `ch` in the request, the quote event and the copy event |
| `node services/japan-esim/test.cjs` | passed; `ch` in the price request, seller link unchanged |

On the public site, 18:16 UTC: a headless browser followed the interview pin's link in English and Russian to the price page and asked for a price for its own link; the request and the quote event carried `from=interview&ch=pinterest`. Seller calls and events were answered locally, and a headless user agent is in the excluded audience. All 140 pages and scripts that do not carry prices equal a build of main; the 65 country pages differ from it only by the host's price refresh. Eight pins are public since 17 December, each with `?from=pinterest`; one of them leads to the interview calculator (record in the sibling PromoMaterials tree, `pinterest/consumer-portal-2026-12-17/published.md`). Until the rollout a visitor who goes from that pin to the price page is counted there without a channel.

## What the roll touched

The roll touched `portal.js`, `explore.js` and the translated copies `<lang>-explore.js`, `<lang>-esim.js` and `<lang>-transcription.js` for ru, es, fr and zh under `/var/www/modelmarket-services`, and `index.html` with `app.js` of both `/var/www/modelmarket-transcription` and `/var/www/modelmarket-japan-esim`. The nginx site and the portal snippets did not change: `/services/portal.js` is already served, and both English pages allow scripts from the same origin only.

## Review of the video traffic, 20 December 2026 UTC

The read-only run on factory-vps at about 18:20 UTC for 16–20 December counted 66 browser-classified page loads (12 on 17 December, 13 on the 18th, 7 on the 19th and 34 on the 20th so far). The page loads included 15 with the YouTube channel label and 10 opens of the transcription quote page. The only seller steps in this audience were four automatic Japan price requests and four displayed prices for each of Tutu and Atli. There was no recorded manual transcription quote or seller handoff.

A second pass used the same audience split and grouped the marked YouTube page loads by minute, destination and referrer host. Twelve occurred in pairs at the exact scheduled minute of six releases (18–20 December, at 13:00, 15:00 or 19:00 UTC). Six carried `www.google.com` and six `web.whatsapp.com`. The other three had no referrer. None had a YouTube referrer. The YouTube Data API showed three public views on the 18 December podcast video and zero on each of the other five public videos in the checked set. These are aggregate measurements with different update delays. The exact publication-time pairs look automated; do not report them as confirmed people, WhatsApp referrals or customer acquisition. The observed traffic does not establish that the six WhatsApp requests were human forwarding. No individual address or raw user agent was exported.
