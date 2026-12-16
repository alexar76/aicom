# Nine studies on HISTOR's database (owner 2026-12-14)

Owner, 2026-12-14 ~21:00 UTC: «базу копируем локально и смотрим; пишем все 9 исследований и статьи по ним в блоге и на
дев ту, публикуем в блюскай в расписание (как и на дев ту)».

## Data copy

- Source: HISTOR's own daily local backup `histor-new:/var/backups/histor/histor-20261214T140207Z.dump`
  (pg_dump custom format, taken 2026-12-14 14:02 UTC by `histor-backup.service`, 14,462,840,463 bytes,
  sha256 `0732b3b55cc4b0d1fd2d778e8e821bb0ea8fd5a7528cc835f8d433932e3ad68a` on the host).
  Downloaded over ssh with `nice`/`ionice -c3` and resume; no new load on HISTOR's database.
- First attempt (abandoned): `pg_dump -Fc -Z zstd:9` from the physical standby on the WAL host (108.165.236.84),
  with `max_standby_streaming_delay = -1` set for the run. It wrote ~10 MB/min (slow disk, ~45 % CPU steal on that
  VM), so it was stopped after 5 minutes; the setting was reset (checked: `30s`, nothing in postgresql.auto.conf) and
  the partial file and scripts were removed. HISTOR's WAL confirmations stayed at their usual rate meanwhile.
- Local copy: `/Users/alex/Desktop/ai_tests/aicompany/histor-research-data/` (outside git; the raw dump is not
  published). Restored into the Mac's Postgres 18 as database `histor_research`.
- Snapshot time for every number in the articles: the dump's start, 2026-12-14 14:02 UTC.

## Topics

Three of the nine first ideas were already published by us, so they get a new angle (prior-art rule, memory
`prior-art-search-before-article`):

| # | Topic | Our earlier post | This study |
|---|---|---|---|
| 1 | Token cost of a server's tool list | what-an-mcp-servers-tool-list-costs (34,374 servers) | How the cost moved over time: which servers grew, by how much, and when |
| 2 | Protocol adoption | which-mcp-servers-speak-2026-07-28 | Transports (SSE → streamable HTTP) and tool annotations / outputSchema adoption |
| 3 | Clones and templates | — | Identical tool sets across distinct endpoints: how many really different servers |
| 4 | Tool-name collisions | — | Same tool name across servers; chance of a clash for an agent with N servers |
| 5 | Changes without a version bump | 4282-mcp-servers-changed…, same-mcp-version… | Flapping: tool lists that change and change back (A/B, replicas, deploys) |
| 6 | Package vs live server | — (cards vs served was a different comparison) | npm/PyPI package's tool list vs the same project's remote endpoint |
| 7 | Lifetime | — | Survival: first listed → last answered; how many die, how fast, by registry |
| 8 | When servers change | — | Change timing by weekday / hour (UTC) and the cadence per server |
| 9 | Where they are hosted | — | Hosting concentration (IP/ASN/provider) and post-quantum TLS support |

## Prior art (searched 2026-12-14)

- Collisions: Microsoft Research, "Tool-space interference" (1,470 servers, name collisions named as a problem);
  dev.to/theopslog "Nearly half of MCP servers expose tools an agent could plausibly confuse" (377 servers, within-server
  lexical similarity); dev.to/kenimo49 "I wired 8 MCP servers into one Claude agent: 3 pairs fought over the same tool
  name"; arXiv 2510.16558 ("tool confusion" as a threat); arXiv 2603.18063 (MCP-38 taxonomy). Nobody found measures
  cross-server exact collisions over the whole public population.
- Clones / redundancy: arXiv 2509.25292 "A Measurement Study of Model Context Protocol" (>50 % placeholders, forks or
  abandoned, by repository activity); dev.to/vdineshk dedup of 22,561 registry servers; SafeDep "The State of MCP
  Registries" (CI republishing duplicates); UpGuard on lookalike names. None compare served tool sets.
- Annotations / transports: MCP blog 2026-03-16 "Tool annotations" says adoption is uneven but gives no number; spec
  changelog 2026-07-28 deprecates HTTP+SSE. No measured shares found.
- Lifetime: arXiv 2509.25292 (repository activity, not endpoint liveness); Oktopost "most servers stop updating"
  (13,554 listed ≥ 90 days, 54.5 % one version); dev.to/theopslog "1 in 10 is broken" and its correction (297 remotes;
  448 moved-server pairs, 41.5 % dead at both ends); Pebblous random-sample probe (400 servers, 48.8 % handshake).
  Snapshots only; no survival curve from repeated reads.
- Flapping: only load-balancer/session write-ups (DZone, Speakeasy gateway docs, a Lucid community thread on partial
  tool sets). No population measurement.
- Hosting / PQ TLS: provider marketing and hosting roundups (Cloudflare, Vercel, Modal); no measurement of MCP
  endpoints' hosting or TLS key exchange.

Each article cites the closest of these and says what is new.

## Schedule (three posts a week, 08:00 UTC, blog first at 07:50)

Scheduled 2026-12-14/15 (skipping 25 Dec and 1 Jan). Blog: prepared releases chained on factory-vps, timers
`blog-post-<stamp>` (unit files, Persistent=true), each switching at 07:50 UTC. DEV.to: 08:00 UTC, canonical to the blog,
`ai_disclosure_level: not_disclosed`; responses in `PromoMaterials/devto/histor-studies-2026-12/responses/`. Bluesky:
our own text at 08:10 UTC (retries 09:10 and 12:10) by `bsky-histor-<day>.timer` on admin-vps, only once the blog page
answers 200 (`/root/bsky-histor-studies/post.sh`, log `post.log`, `<day>.done` after posting); the nine URLs are marked
delivered in KERYX's blog relay state so the relay does not announce them a second time.

| Day (UTC) | Article (blog slug) | Study | DEV.to id |
|---|---|---|---:|
| Fri 18 Dec | nine-in-ten-remote-mcp-hosts-accept-post-quantum-tls-a-node-20-client-never-asks-for-it | 9 | 5266573 |
| Mon 21 Dec | nearly-half-of-the-registrys-remote-mcp-servers-never-answered-the-ones-that-did-mostly-still-do | 7 | 5266574 |
| Wed 23 Dec | 1048-mcp-servers-have-a-tool-called-search-connect-ten-and-a-name-clash-is-a-one-in-four-chance | 4 | 5266575 |
| Mon 28 Dec | three-hosts-serve-one-in-six-live-remote-mcp-servers-in-the-registry | 3 | 5266576 |
| Wed 30 Dec | 658-mcp-servers-changed-their-tool-list-and-then-changed-it-back-often-within-the-hour | 5 | 5266577 |
| Mon 4 Jan | remote-mcp-tool-lists-grew-55-in-two-months-forty-servers-added-40-of-the-tokens | 1 | 5266578 |
| Wed 6 Jan | three-in-five-tools-on-remote-mcp-servers-say-they-only-read | 2 | 5266581 |
| Fri 8 Jan | the-npm-package-and-the-hosted-endpoint-of-the-same-mcp-server-agree-29-of-the-time | 6 | 5266582 |
| Mon 11 Jan | mcp-servers-change-their-tool-lists-at-3-pm-utc-and-friday-is-no-quieter-than-monday | 8 | 5266583 |

The 30 Dec post first had the slug and title "…most within an hour"; 40% of reversals come within the hour (median
1.04 h), so it was renamed to "…often within the hour" on 15 Dec before anything was published (blog chain from 30 Dec
rebuilt, DEV.to 5266577 and 5266583 updated).

## Population rules used in every article

- Snapshot: HISTOR backup of 2026-12-14 14:02 UTC. "Live" = not delisted and a tool list read in the last 14 days
  (last_ok >= 2026-11-30 14:02 UTC).
- The three hosts that serve over 1,000 registry endpoints each from one catalogue are left out of per-server
  statistics and named in study 3: agent-observatory-sensor.nolimit-observatory.workers.dev (2,365 live),
  gateway.pipeworx.io (2,107 live; 232,083 of 347,769 recorded remote tool-list changes), api.mcp.ai (1,122).
- HISTOR stopped reading SSE endpoints in late October (`transport-not-observed`), so SSE is counted from registry
  declarations only.

## Found and fixed on the way (blog tooling, main 503570eb2, 7e7d88fcf)

- `schedule_release.sh` fallback copied the post folder *into* an existing folder (assets staged for DEV.to), nesting
  it as `<slug>/post/`: the 14 Dec article (another session's) answered 403 on the blog while live on DEV.to. Live
  copy fixed 2026-12-14 ~23:00 UTC by copying the files up; script now copies the folder's contents.
- `deploy.sh` no longer rotates prepared releases away.
- `build.py` stages images and attachments of blog-first posts under embargo in every build (no page, no index, feed
  or sitemap entry), so a deploy before a scheduled post no longer drops the figures its DEV.to copy points at.
- The 14 Dec post entered the feed with the deploy of 2026-12-14 22:57 UTC; KERYX announced it on Bluesky at 23:11 UTC.
