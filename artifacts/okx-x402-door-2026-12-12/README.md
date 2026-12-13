# The x402 door and the Speech is Cheap listing (2026-12-12)

Owner, 2026-12-11/12: Speech is Cheap's pilot had zero jobs after three days («делай 1 и напиши ответ», then «да» to
the door, the catalogue entry and the article; PingBlip subtitles dropped: the Shorts carry no speech). Until today
nothing in the ecosystem showed Speech is Cheap to an agent: not the catalogue, not a door, not a tool. All times UTC.

## What is live

- **Door `https://modelmarket.dev/tools/mcp/x402`**, tool `transcribe_audio` (`okx-a2mcp/src/partners.js`, service
  `transcribe-quote`). It POSTs the job to `https://api.speechischeap.com/v2/x402/jobs/` with
  `X-ModelMarket-Pilot: 1` until 2026-12-23T00:00Z (the pilot's attribution tag; after that no header), reads the
  x402 v2 quote (`PAYMENT-REQUIRED` header, body as fallback), and returns the price, `pay_to`, the quote's own
  resource URL (it names the purchase, `?purchase_id=…`), the headers and body to replay with `PAYMENT-SIGNATURE`,
  and the free job URL. It never fetches the media URL, signs nothing and holds no funds. Limits 10/min, 300/day
  (each call is one quote request to the provider). Docs page and privacy policy (`/tools/mcp`, `/tools/privacy`)
  say what is sent to Speech is Cheap. Counted per tool in `/tools/mcp/_counters` (`x402:tools/call:transcribe_audio:*`).
- **Catalogue entry `speech-is-cheap-transcription`** on the apex hub (`aimarket-hub/aimarket_hub/external_services.py`):
  external directory, REST search and MCP `market_search` for transcribe / speech-to-text / STT / subtitles /
  транскрибация / расшифровка / 转写; not for "image captions", weather or PDF. Same shape as the Agent402 entry
  (provider-direct x402, `price_basis: test_quote` 0.01 USDC from the 2026-12-08 test purchase). The terminal page
  accepts it only with the exact endpoint.

## Rollout

| | image | previous (kept stopped) |
|---|---|---|
| gateway `okx-a2mcp` | `okx-a2mcp:x402-door-20261212` = `sha256:b47b0bb9ee1a…` | `okx-a2mcp-security-prev-1797067898239552885` (`warden-scan-input-20261207`) |
| hub `modelmarket-hub` | `modelmarket-hub:sic-listing-20261212` = `sha256:c091151f4b91…` | `modelmarket-hub-security-prev-1797068478312892651` (`pack-credit-994f5047d`), THEMIS `themis-security-prev-1797068478312892651` |

- Before: every file of the running gateway's `src/` equals main (its `package.json` differs, untouched); the hub's
  `external_services.py`, `mcp_gateway.py` and served `/app/terminal-home.html` equal main. Both images are overlays
  FROM the running image (`kit/`, `hub-kit/`: `expect.txt` checked first, new files checked after the build).
- Gateway rolled 09:26 with `rollout_container.py --health http://127.0.0.1:9485/health`. From outside:
  `tools/list` = `transcribe_audio`; a real call (25 s sample) returned 0.01 USDC, `pay_to` 0x615e…99f1, the
  purchase URL and the pilot header; `input_duration: 2` → `bad_input_duration`; the other five doors list 3/5/3/9/1
  tools as before.
- Hub rolled 09:41:17 by `roll_apex.sh` right after a payout run (borrower: themis only; SQLite backup
  `/root/hub-backups/modelmarket-hub-pre-compactsig-20261212T094117Z.db`). Hub and THEMIS healthy, 0 restarts; the
  next payout run exited 0. `/ai-market/v2/search?intent=transcribe a podcast` → `[speech-is-cheap-transcription]`;
  the directory lists 7 entries; "weather Paris" has no external rows, as before.
- Tests: gateway 125 passed (6 new in `test/partners.test.js`; run with the main checkout's `node_modules`, the
  worktree lacks `@aimarket/x402-cdp`), hub 4534 passed / 70 skipped (catalogue hygiene 15, terminal 16).

Rollback: gateway `python3 /root/okx-x402-door-20261212/rollout_container.py okx-a2mcp --image
okx-a2mcp:warden-scan-input-20261207 --health http://127.0.0.1:9485/health`; hub `bash
/root/hub-sic-listing-20261212/roll_apex.sh modelmarket-hub:pack-credit-994f5047d` (waits for a payout run).
Blog: `ln -sfn /var/www/modelmarket-blog-releases/20261201-081230 /var/www/modelmarket-blog`.

## Quotes read for the price figure

`quotes/quotes.tsv`: Speech is Cheap's free quotes at 09:37 for 6 s to 86,400 s, without the pilot header. One cent up
to 300 s, then a cent per started five minutes (301 s → 0.02, 3,600 s → 0.12, 86,400 s → 2.88). Each quote
opens an unpaid purchase id on their side; nothing was paid.

## Found on the way: two blog posts were never published

The blog posts of 8 and 12 December (DEV 5182740 and 5190886, live on DEV with canonicals to the blog) answered 403
on modelmarket.dev: their transient timers `blog-post-20261208-075000` and `blog-post-20261212-075000` left no
journal entry at all; systemd was re-executed by apt-daily-upgrade on 2026-12-09 06:59 (likely why the 12-12 one
vanished; the 12-08 one is unexplained). The 12-11 post went out only through a separately scheduled `publish.sh`.
Fixed 09:40: a full build of main (`build.py`, seller review clean, 88 posts) as release
`20261212-094004-fix-missed-timers`, switched without `deploy.sh`'s rotation (it would have deleted the previous
live release `20261201-081230`, kept for rollback). Before the switch an rsync dry run showed the same post folders
on both sides; content changes were the index, feed, sitemap, cross-links and the two missing `index.html`.
After: all three posts, `/blog/`, feed and sitemap answer 200 and the index lists the three.
