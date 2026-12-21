---
license: cc-by-4.0
pretty_name: "Top 100 US Podcasts: RSS Archives and Costs"
size_categories:
- n<1K
language:
- en
tags:
- podcasts
- rss
- audio
- transcription
configs:
- config_name: default
  data_files: top100-us-podcasts-2026-12-19.csv
- config_name: access_review
  data_files: access-review-2026-12-21.csv
- config_name: repeat_comparison
  data_files: comparison-2026-12-21.csv
---

# Top 100 US Podcasts: RSS Archives and Costs

This dataset records two measurements of the same 100 US chart podcasts and an access review of 26 shows. On 19 December 2026 we could read 95 shows. Their 85,021 items included 84,979 usable durations totalling **90,123 hours**. At the pilot rates the estimates were **$10,815.21 by card** and **$11,247.28 over x402**.

## Version 3 · repeat measurement on 21 December 2026

We re-ran the deployed calculator for the original 100 show IDs at 10:37–10:38 UTC. It read 104 linked RSS pages for 95 shows and skipped 86 repeated entries. The same five shows returned errors. The new totals are **86,826 items, 91,256.2 hours, $10,951.19 by card and $11,393.34 over x402**. Compared with 19 December, the differences are +1,805 items, +1,133.4 hours and +$135.98 by card.

The same-response checks of four affected feeds confirm an additional 1,857 items from linked pages and 86 repeats removed. Together the net increase in those four is 1,771 items and $131.60 by card. Ordinary catalogue changes between dates also affect the historical comparison.

- `comparison-2026-12-21.csv` has 100 rows, joined by `apple_id`. `old_` and `new_` columns come from the original and repeat runs. `delta_` is new minus old, blank if a quote is unavailable. The original Apple count and original rank are retained. The `pages` and `duplicates` fields describe the new calculation. The timestamp columns bound the new API request. Prices are summed per show, durations are exact in seconds, and the cache may be up to six hours old.
- `rerun-2026-12-21.json` records the new responses and errors, with times. `paired-2026-12-21.json` records the direct comparison using identical RSS responses for the old and new rules on the four affected feeds.
- `rerun.py` reproduces the repeat requests given the original JSON and an output directory, using the deployed calculator on the ModelMarket host.

[Full repeat analysis and figures](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/#repeat-measurement-with-the-updated-calculator).

## Correction · 21 December 2026

The original labels inferred archive completeness from episode counts. Version 2 preserves the measurements and changes the values of `status` from `full` to `at_least_90_pct` and from `trimmed` to `below_90_pct`. The new `seconds` column preserves precision when adding durations. Existing readers filtering on the old labels should update their filters.

- 69 first pages reached at least 90% of Apple’s lookup count. Their card subtotal was $9,907.88.
- 26 fell below 90%. Their first pages add $907.33. Both groups contribute to the total.
- 5 rows retain `not_read`. Three feeds exceeded 25 MB and two lookups yielded no usable feed URL. Their prices are blank.
- 42 items lacked usable durations. The estimates exclude them.

[Read the article and all 26 reviews](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/#all-26-shows-checked-individually) or [check a current feed](https://modelmarket.dev/services/podcast-catalogue?ch=hf).

## What the two snapshots measure

**19 December** — `top100-us-podcasts-2026-12-19.csv` contains one row per chart position. Apple’s US chart updated at 19:43 UTC. The run ended at 19:46 UTC. Our service can cache a response for six hours. We compared RSS item counts with iTunes lookup `trackCount`. A count ratio cannot establish availability, archive completeness or a paywall. There is no assumed ceiling on Apple’s count.

We summed declared `itunes:duration` values and rounded the card quote per show. Use `sum(seconds) / 3600` for combined hours. The x402 quote uses per-item rounding. No audio was transcribed or checked against the declared durations. Estimates use Speech is Cheap’s 19 December pilot rates. ModelMarket built the calculator for that pilot.

**21 December** — `access-review-2026-12-21.csv` covers exactly the 26 flagged shows. Join on `apple_id`. Six shows explicitly offered past episodes or a full catalogue with a subscription. Some also offer free access elsewhere. Extra pages, release schedules and bonus episodes can also affect the counts. The review records uncertainty wherever the evidence does not explain the gap.

Following explicit next links yielded 1,171 distinct GUIDs for The Moth and 1,274 for Pod Save America. A GUID identifies a feed item. Multiple editions can share the same audio. These later pages are excluded from the 19 December prices. The Apple sample covers up to 25 IDs per show. Early releases can become free later. The original totals do not support retrospective item-by-item matching.

## Files and sources

- `data.json` is the [original snapshot](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/data.json). The chart URL, timestamps, per-show totals and errors are preserved.
- `access-review.json` contains [the follow-up evidence](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/access-review.json), including next-page URLs, per-page counts and source links.
- `measure.py` documents the original run. It requires the ModelMarket catalogue service on localhost and an Apple chart file. The article includes a standalone Python example for a current feed.

## Chart columns

| Column | Meaning |
|---|---|
| `rank` | Position in Apple's US Top Shows chart at 19:43 UTC, 19 December 2026 |
| `apple_id` | Apple Podcasts collection id |
| `show` | Show name as the chart gives it |
| `publisher` | Publisher (artist name) as the chart gives it |
| `genre` | First genre in the chart entry |
| `status` | First-page RSS count relative to Apple trackCount (at_least_90_pct, below_90_pct or not_read) |
| `not_read_reason` | Read failure (feed_over_25mb or no_feed_in_lookup) |
| `apple_episode_count` | iTunes lookup trackCount for this show |
| `feed_episodes` | Items on the first public RSS page |
| `episodes_with_duration` | Feed episodes that declare a duration |
| `episodes_without_duration` | Items without usable durations, excluded from prices |
| `first_episode` | Date of the oldest episode in the feed (YYYY-MM-DD) |
| `last_episode` | Date of the newest episode in the feed (YYYY-MM-DD) |
| `hours` | Declared hours on the first page rounded to one decimal |
| `average_minutes` | Average declared episode length, minutes |
| `longest_minutes` | Longest declared episode, minutes |
| `cost_usd_card` | Speech is Cheap card price of $0.002 per minute of total audio, rounded up to the cent |
| `cost_usd_x402` | Speech is Cheap x402 price of one cent per started five minutes of each episode |
| `seconds` | Declared seconds before rounding, used for the combined duration |

## Follow-up columns

| Column | Meaning |
|---|---|
| `rank` | Original US chart position |
| `apple_id` | Join key for the 19 December snapshot |
| `show` | Show name |
| `group` | Main finding from the review, with possible overlap between mechanisms |
| `evidence` | Observed evidence and limits of the finding |
| `apple_us` | US show page |
| `other_sources` | Additional source URLs separated by spaces |
| `rss_url` | Public RSS URL checked on 21 December |
| `first_page_dated_items` | Items with dates on the first page on 21 December |
| `first` | Earliest date on that page |
| `last` | Latest date on that page |
| `linked_pages_including_first` | Pages followed for feeds with explicit next links, otherwise blank |
| `distinct_guids` | Distinct item IDs across those pages, otherwise blank |
| `apple_sample_size` | Distinct episode IDs sampled on the first US All Episodes page |
| `apple_sample_without_free_version` | Sampled IDs with hasFreeVersion false, including early releases |

The dataset is licensed under CC BY 4.0. Names, publishers and genres come from Apple’s US chart. AI tools assisted with the scripts, analysis and writing.
