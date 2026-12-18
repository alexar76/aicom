# Buyer traffic tests · 17 December 2026

Both links went live at 18:03:39 UTC in the English, Russian, Spanish, French and Chinese editions.

| Placement | Destination | Label |
| --- | --- | --- |
| [Seven-day mobile data guide](https://modelmarket.dev/services/travel), below the estimate | [Japan eSIM comparison](https://modelmarket.dev/services/esim/japan?from=japan-guide) | `japan-guide` |
| [Podcast season cost calculator](https://modelmarket.dev/services/audio/podcast-transcription-cost), below the episode estimate | [Speech is Cheap quote form](https://modelmarket.dev/services/transcription?from=podcast-quote) | `podcast-quote` |

The podcast button adds the first episode's duration to the URL fragment. Users enter a public media URL and submit the quote themselves. The link's `from` remains the placement. An earlier channel, when present, stays in `ch`. Use the `via` column to measure the placement across channels. On Japan, distinguish the automatic price fetch from a seller click. For transcription, report sample and custom requests separately, then count valid prices shown. Sellers confirm any completed purchases.

Run the [funnel counter](../../services/guides/funnel.py) for 17–22 December UTC for the Speech is Cheap closeout and use the exact start above for comparisons against the deployment log. The labels were introduced in this release. Include rows whose `via` is `japan-guide` or `podcast-quote`. Browser rows can include previews or repeated views. The production browser check used an excluded user agent and intercepted price, click and quote events locally.

## Verification and release

- Main 2ff4bae8b, including the attribution code already in 715fb0480. All 28 deployed paths matched the prior main release (679cae9da) before installation and matched the release manifest afterwards. Backups and both SHA-256 manifests are in `/root/mm-pilot-placements-2ff4bae8b.Nko3x4` on factory-vps. Nginx serves the changed static files directly. The first upload stopped at the manifest count check before touching any served files.
- 11 Python tests passed. The portal suite covered the 165 canonical pages and both new placements in every language. The explore, Japan and transcription browser suites also passed. On the public site, Playwright followed both links in all five languages and confirmed the placement on a simulated Tutu outbound click and a simulated custom transcription quote request. The podcast run also preserved `ch=youtube` and passed the first episode's duration to the form. It intercepted seller calls and submitted no payment.
- Before rollback, check that the current files still match `release.txt` and restore the corresponding originals for this release only. Keep the backup and both manifests.
