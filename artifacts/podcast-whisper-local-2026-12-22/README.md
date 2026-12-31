# Local Whisper.cpp comparison — 22 December 2026

The MacBook Air M4 (32 GB RAM, arm64, macOS 27.0.1) ran Whisper.cpp 1.9.6 with Metal. The two LibriVox recordings were timed twice for each of two English models, once per new CLI process. The timer covered model load through JSON output. The downloads, conversion and electricity were outside the timed scope. The benchmark records eight successful transcriptions, the source and model hashes, the selected Apple M4 backend, wall times and the median/range of audio hours per processing hour.

| Model | Median rate | Observed range | Calculated minutes per audio hour |
|---|---:|---:|---:|
| base.en | 28.759× | 28.060–43.858× | 2.086 |
| small.en | 13.484× | 11.546–14.367× | 4.450 |

- [Measurement runner](benchmark.py) and [raw results](results.json), recorded at 08:46:30–08:51:25 UTC. The published copies are byte-identical to these files.
- [Figure source](make_figure.py) and [cover source](cover.svg). The models and source audio were downloaded to `/private/tmp/aicom-whisper-bench-20261222`, outside the repository. No paid call was made.
- [Revised article](https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/#local-whispercpp) and [RSS calculator](https://modelmarket.dev/services/podcast-catalogue). The calculator uses rounded medians 28.8 and 13.5 and accepts custom throughput, average watts and tariff. The article distinguishes the estimated managed charge from time and optional electricity on a local computer, and states the limits of the extrapolation. Quality, provider processing time and wall power were unmeasured.
- [DEV.to article 5314579](https://dev.to/alexar76/what-would-it-cost-to-transcribe-the-top-100-podcasts-15nd) updated in place. The authenticated and public article response confirmed the new body matches the canonical Markdown. The author was `alexar76`, with the prose AI disclosure retained. The response is in the corresponding PromoMaterials DEV.to pack.

## Production checks

Main commits `ce6b9e708` and `8ac894133` pushed to Gitea. The Gitea gate passed Python, Vulnetix and Semgrep checks. The 17 podcast feed server tests and browser fixture tests passed. The browser test checks preset values against the original JSON, custom speed, electricity calculation, invalid and empty fields, mobile overflow, share links and unchanged event behavior. The full public blog build and seller-review check passed.

At deployment, the current static calculator's three file hashes and the live article, cover and blog metadata hashes matched the previous main build. The current blog release and all eight prepared future releases received the new article, associated assets and the podcast card/entry metadata in place. Existing unrelated cards and scheduled timer expectations were retained. Files were atomically replaced to keep hard-linked releases separate. Backup and deployment log on factory-vps at `/root/podcast-whisper-20261222-0856/rollback` and `/root/podcast-whisper-20261222-0856/deploy.log`. No old release was removed.

Public browser verification at 1280 and 390 px: Lex Fridman Podcast returned $159.79 at the provider's card rate, 46.2 hours with base.en and 98.6 hours with small.en. A user-entered 30 W and $0.20/kWh estimated 1.387 kWh and $0.28 for base.en. All article images loaded and all five new benchmark files and the revised cover returned HTTP 200. No horizontal document overflow, no script errors. The test intercepted event requests to avoid adding synthetic client events to the pilot funnel. It performed only free feed lookups and no transcription purchase.
