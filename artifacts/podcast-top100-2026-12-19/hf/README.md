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
---

# Top 100 US Podcasts: RSS Archives and Costs

Apple's US top 100 podcasts on 19 December 2026, with what each show's public RSS feed holds: how many episodes, how many hours of declared audio, how far back it goes, and what transcribing all of it would cost at one provider's list price.

Written up in the article [What Would It Cost to Transcribe the Top 100 Podcasts?](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/). Any single show can be checked again with the [podcast catalogue calculator](https://modelmarket.dev/services/podcast-catalogue?ch=hf).

## What is in it

One row per chart position, 100 rows. Nothing was transcribed: every number comes from the episode durations each publisher declares in its own feed (`itunes:duration`).

- **69 full feeds** list at least 90% of the episodes Apple counts. Together: 74,123 episodes, 82,563 hours, $9,907.88 by card, $10,286.01 over x402.
- **26 trimmed feeds** list fewer than 90% of Apple's count (The Daily: 74 of 2,816). Their hours and costs cover only what the feed lists; the article leaves them out of totals.
- **5 shows not read**: three feeds are larger than the 25 MB the calculator accepts, two had no feed in the iTunes lookup.
- 42 episodes declare no duration (41 of The Glenn Beck Program, 1 of The Joe Budden Podcast) and are not priced.

## How it was made

1. Apple's chart JSON (`rss.marketingtools.apple.com/api/v2/us/podcasts/top/100/podcasts.json`), updated 19:43 UTC.
2. One iTunes lookup request for the 100 ids: each show's feed address and Apple's episode count.
3. Each feed read once by the podcast catalogue service on modelmarket.dev, one show at a time, at 19:46 UTC. `measure.py` is the script that ran.

## Columns

| Column | Meaning |
|---|---|
| `rank` | Position in Apple's US Top Shows chart at 19:43 UTC, 19 December 2026 |
| `apple_id` | Apple Podcasts collection id |
| `show` | Show name as the chart gives it |
| `publisher` | Publisher (artist name) as the chart gives it |
| `genre` | First genre in the chart entry |
| `status` | full: the feed lists at least 90% of the episodes Apple counts; trimmed: fewer; not_read: the feed was not read |
| `not_read_reason` | Why a feed was not read: feed_over_25mb or no_feed_in_lookup |
| `apple_episode_count` | Episode count from the iTunes lookup (trackCount); it seems to stop near 2,000 for long-running shows |
| `feed_episodes` | Episodes listed in the public RSS feed |
| `episodes_with_duration` | Feed episodes that declare a duration |
| `episodes_without_duration` | Feed episodes with no declared duration; these are not priced |
| `first_episode` | Date of the oldest episode in the feed (YYYY-MM-DD) |
| `last_episode` | Date of the newest episode in the feed (YYYY-MM-DD) |
| `hours` | Sum of declared durations, in hours |
| `average_minutes` | Average declared episode length, minutes |
| `longest_minutes` | Longest declared episode, minutes |
| `cost_usd_card` | Speech is Cheap card price: $0.002 per minute of total audio, rounded up to the cent |
| `cost_usd_x402` | Speech is Cheap x402 price: one cent per started five minutes of each episode |

## Limits

- A declared duration is a claim; nothing here checks it against the audio.
- Apple's chart moves every day; this is one snapshot.
- Prices are Speech is Cheap's list prices on 19 December 2026 and no one else's. ModelMarket lists this provider in its catalogue.
- Apple's lookup count appears capped near 2,000, so a few full feeds list more episodes than Apple counts (Joe Rogan: 2,802 against 2,000).

Data: CC BY 4.0. Show names, publishers and genres are as Apple's chart lists them.
