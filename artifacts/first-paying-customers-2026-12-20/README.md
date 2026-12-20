# First three paying customers · acquisition run started 20 December 2026

A customer is a distinct external buyer whose paid delivery or completed seller order is confirmed by the provider or payment record. Keep the hub's tests, seller probes, catalogue verification purchases, quotes and browser-like opens outside that number. The initial customer count for this run is zero confirmed. The existing partners retain their own payment and fulfilment terms.

## Paths and current status

| Pilot | Visitor path | Evidence and next milestone |
| --- | --- | --- |
| Speech is Cheap | [Search a podcast](https://modelmarket.dev/services/podcast-catalogue), select a recent episode and review the free provider quote | One quote for a user's real episode, followed by a seller-confirmed paid job. First window ends 23 Dec 00:00 UTC. |
| Tutu and Atli | [Compare prices in 38 destinations](https://modelmarket.dev/services/esim), enter travel duration/data, open seller checkout | One completed referred order. Tutu independently checked the agent prices and partner markers; its reporting window runs through 10 Jan 2027. |
| HISTOR/WARDEN | [Watch](https://histor.modelmarket.dev/watch), choose 1–3 public MCP endpoints, contact the team for a monitored pilot | First team that asks for onboarding. Public Watch plan: $29/30 days, up to 100 servers. At the live /api/v1/watch/plan check, card.enabled=false (production Stripe key isn't configured); the pilot contact is available. |
| Ni Biashara | /tools/mcp/x402, check_carrier tool | First paid test was refused with a non-retryable 503 and no settlement, as recorded on 20 Dec. An unpaid freight taste subsequently returned a carrier result (cached observation at 18:06:59 UTC). Wait for the vendor's paid SKU to be confirmed after the owner's reply. |

The owner's screenshot of Sent mail confirms the Podnews tip, Tutu and HALOWERK messages went out on 19 December and the reply to Craig went out at 19:06 CET on 20 December. No repeat mail was sent. The owner previously requested waiting for a referred customer before asking current providers for placements.

## Customer-facing changes

Main f04cea847. Installed on factory-vps at about 18:37 UTC; the 26-file manifest checked every deployed path against its previous main source, then verified the new bytes. The podcast catalogue service restarted and is active; aicom-funnel.timer is active. The daily collector on attested also matches the new main file and its timer is active. Backups: /root/mm-first-buyer-f04cea847 on each host. [Before hashes](before.sha) · [After hashes](after.sha).

- The catalogue feed response includes five recent, suitable public enclosures with declared durations. The user selects an episode, reviews URL/duration on the existing quote form, then explicitly requests the quote. The media link is passed in the fragment, never in the request URL or event journal. The catalogue does not download the audio.
- Kaggle is now an accepted source marker across the portal, including the newly published [top-100 RSS dataset](https://www.kaggle.com/datasets/alexar76/top-100-us-podcasts-rss-archives-2026). Local calculators count explicit, valid input once per page and the daily report lists tool actions by channel, alongside the views and seller steps. No document text, filenames or input values enter those events. A page load alone generates no new estimate event. This improves the signal independently of the earlier preview-like page loads.
- Checks: 11 catalogue Python tests; 18 funnel/portal unit tests; 26 outside-signals tests; structured data checks (253 portal tools and 3 standalone pages); podcast catalogue, transcription, Japan, explore, guide and 286-page portal browser suites.
- Public check at 18:41 UTC: real Lex Fridman RSS (506 listed episodes) gave five selectable recent episodes. The browser at 390 px carried the chosen public URL and declared duration to the quote form with Kaggle retained as the channel. The quote endpoint was blocked in the browser test; no media was fetched by the catalogue, no payment or price request was sent. [Episode selector](episode-mobile.png) · [Quote form](quote-mobile.png).

## Distribution

| Channel | Publication | Target |
| --- | --- | --- |
| Bluesky | [Published 20 Dec](https://bsky.app/profile/alexar76.bsky.social/post/3n54o6wxhto2u) | New 38-country eSIM comparison |
| Telegram | [Published 20 Dec](https://t.me/just_for_agents/536) | Travel assistant builders, agent MCP door and tagged retail comparison |
| Bluesky | 21 Dec 12:45 UTC ([planned record](https://bsky.app/profile/alexar76.bsky.social/post/3n56kwwuus22z)) | Selecting one episode in the podcast calculator |
| Bluesky | 21 Dec 18:15 UTC ([planned record](https://bsky.app/profile/alexar76.bsky.social/post/3n575ezmwc22z)) | HISTOR Watch team onboarding |

The two timers on admin-vps were checked in the production DIOSCURI container in dry-run and are enabled for their UTC slots. The runner uses a single record key per post, checks the account and checks for existing text before publishing. The exact publication texts and receipts live under sibling PromoMaterials/outreach/first-paying-customers-2026-12-20.

## Measurement

Read the existing daily portal digest for tool actions, explicit requests and seller handoffs by channel. Add separately the provider's final reconciliations of paid customer deliveries. A partner's checkout link is not a paid order. Keep the pilot cutoff and each channel's actual start time; do not aggregate page opens as new people. The 24 new country comparisons and agent registry coverage were already rolled by the colleague before this campaign; no repeat deployment of those changes was made.
