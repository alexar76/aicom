# GitHub referrals for HISTOR and WARDEN

The campaign went live on 25 December 2026. The existing redirects on ModelMarket lead to fixed GitHub destinations and carry a source label. The [demand export](https://verify.modelmarket.dev/demand.json) refreshes every ten minutes. Read `github_outbound.repos.<project>.<source>` for browser redirects and estimated distinct clients within each placement. Known bots, fleet and operator addresses, previews with recognised crawler agents, and HEAD requests are filtered by the exporter. GitHub records destination traffic independently.

| Project | Site placements | ModelMarket blog | DEV.to |
| --- | --- | --- | --- |
| HISTOR | `site-nav`, `site-hero`, `site-footer` | `blog-package-releases` | `devto-package-releases` |
| WARDEN | `site-hero`, `site-footer` | `blog-description-review` | `devto-description-review` |

At 04:21 UTC on 25 December, all new placements had zero redirects. The previous deployments had accumulated 19 redirects for HISTOR and 27 for WARDEN since 13 December 14:31 UTC. WARDEN's were 19 from its blog article, seven from Bluesky and one from X. The export retained these counts after QA.

## Production and verification

- Factory. The exporter matches main. The two published blog pages and the copies in the seven prepared releases from 28 December to 13 January carry the same placement links. Backup bundles are `/root/github-referrals-20261225.Hw6E4d` and `/root/github-referrals-blog-queue-20261225.xg_ve4o0`.
- HISTOR. The live nginx site now includes the tracked links from main. The temporary HTML substitutions match only the old template, and are combined with the research links already served on the home page. The container template rebuild and the statistics footer link in main were left for the next image deployment. Backup bundle is `/root/github-referrals-20261225.t9KaFo`.
- WARDEN. The published page has the two link changes from main. It still shows package 0.43.5 because npm returned 404 for the unrelated 0.44.0 snippets already in main. Backup bundle is `/root/github-referrals-20261225.ay302w`.
- The existing DEV.to copies received their own labels. The six public pages showed the links on 1440 px and 390 px viewports. All nine placement URLs returned HTTP 302 to the expected repository and `Cache-Control: no-store`. The demand-export suite passed 12 tests, the WARDEN landing suite passed eight and nginx validation passed.
