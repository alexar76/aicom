# Referring sites from the nginx logs, handed to the Multica agent «вжик» (2026-12-03)

Owner, 2026-12-03: «делай» — after the question what the referring sites in the nginx logs are and why connect them.
A page on someone else's site that links to ours is visible only in our own access log. The outside-signals review of
the same day found three things that way and no other (a publisher's site showing the HISTOR badge, an outside page
built on HISTOR's API, an automatic copy of our articles). Now it is read daily and reaches the owner through вжик.

Code: `multica/signals-watch/` (`referrers.py`, `nginx_include.py`, `install_referrers.sh`, the two
`aicom-referrers.*` units, `aicom-referrers.nginx.example`; `collect.py` reads the summaries). Tests: 24
(`python3 -m unittest multica/signals-watch/test_referrers.py multica/signals-watch/test_collect.py`).

## What runs where (times UTC, from the servers)

| Host | What | Since |
|---|---|---|
| HISTOR host | `aicom-referrers.timer` 07:20 daily → `/var/www/aicom-referrers/referrers.json`; nginx `/.aicom/referrers.json` | 14:16 |
| factory-vps (modelmarket.dev and every other site of that host — one access log) | the same | 14:18 |
| attested (Multica) | `collect.py` reads both summaries at 07:40; вжик's task at 08:10 | 14:20 |

- Only the collector's host may read the summaries: 200 from attested, 403 from the web hosts themselves and from
  the Mac (checked on both sites). The summary holds no client addresses, user agents or query strings.
- nginx: one include line with an optional mask in the TLS server block of each site
  (`include /etc/nginx/snippets/aicom-referrers.con[f];`); the snippet is host-local because it names an address.
  The HISTOR site file on the host equals `histor/deploy/nginx/histor.modelmarket.dev.conf` again (12b935d9…); the
  live modelmarket.dev site is certbot-managed and differs from the repo template as before, the same line is in both.
  `nginx -t` passed before each reload; `/`, `/blog/`, `/ai-market/v2/health`, the agent card and HISTOR's home page
  and runtime record answered as before.
- Addresses of our servers (not counted as visitors) are in `/etc/aicom-referrers.env` on each host, mode 600; they
  are not in the repository.
- The run takes 3–7 s of CPU a day per host. The first version took 54 s (the time of every line was parsed);
  the day is now worked out once per log hour.

## First readings

For 2026-12-02: HISTOR — 4 sites (a8q9.cn and m.a8q9.cn, homouniversalis.ai, mcpservers.org), search: Baidu 6,
Google 1. modelmarket.dev — 6 sites (agenteconomy.report and datoka.dev calling x402 routes, engage.cloud.microsoft,
nextfuture.io.vn, the DEV.to Fastly mirror, zekaiwork.com), search: Google 7. The collector's first reading at 14:20
was a baseline: nothing reported as new, no source failed.

So that вжик does not announce long-known sites one by one, the sites of the fourteen days of logs kept on the
hosts (2026-11-19..12-03) were added to the collector's seen list by hand: 64 keys in all
(`referring-sites-2026-11-19..12-03.tsv`, one streaming pass per host). Not looked at one by one; several are
plainly forged referrers (a casino, binance.com, a hosting reverse name).

What was decided while checking the output against the hand-made review:
- a GET answered 302 or 402 counts as a visit (a short link; an outside page calling a paid route got the price);
- a crawler that sends its own site as the Referer is not a visit (boternity.com reads our JWKS with a bot agent);
- `seen` keeps the day a key was last seen (it kept the first day): a site that links every day is not announced
  again after 120 days, one that was gone that long is.

вжик's task text (`instructions.ru.md`, autopilot 54080e3d-…) says how to pass these lines on: the site, our page,
the count, no guessing what the site is; the search counts once a week, on Mondays. The task text in Multica equals
the file (sha256 d2b43194… without the final newline).

## Not seen yet

The first scheduled chain: summaries 07:20, collector 07:40, вжик 08:10 on 2026-12-04.

## Mistakes of this rollout

- The fourteen-day reading was first written to hold every log line in memory and pass over them fifteen times; it
  was stopped after two minutes on the HISTOR host (335 MB, one leftover process ended by hand) and before it
  reached factory-vps, which had 1.2 GB of memory available. Rewritten as one streaming pass.
- `scripts/scrub_private_hosts.sh --help` has no help: it ran the scrub in the worktree and rewrote six files of
  `artifacts/lottery-migration-2026-11-07/` (19 lines, addresses → documentation addresses). They are not in this
  commit; putting them back with `git checkout` was refused to the agent and is left to the owner.

## Undo

Each web host: `systemctl disable --now aicom-referrers.timer`, remove `/etc/nginx/snippets/aicom-referrers.conf`
(the include has an optional mask, the site file can stay), `nginx -t && systemctl reload nginx`. Site files before
the change: `/root/nginx-backups/*-before-referrers`. attested: the previous `collect.py`, unit, state and task
text are in `/root/aicom-signals-prev-20261203/` (`state.before-seed.json` is the state before the hand-added keys).
