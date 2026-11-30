# Home page Organization markup on modelmarket.dev, 2026-11-29

SEO survey 2026-11-29 (artifacts/seo-2026-11-29), point 7: the brand query "modelmarket" had dropped out of Google's
top 10. The home page's Organization now carries `alternateName` ["AIMarket", "AIMarket hub"] and `sameAs` for the
profiles that exist (checked 29 Nov): GitHub, DEV, Bluesky, PyPI user, npm user (registry lists alexar76 as maintainer
of @aimarket/warden; the npm site answers bots 403), Hugging Face user, the HISTOR dataset on Hugging Face.

Rolled 2026-11-29 18:08:44Z after a payout run (borrowers = themis), image
`modelmarket-hub:atli-quote-20261129-homesameas-20261129` FROM the running `atli-quote-20261129` (another session's
Atli eSIM roll, which kept the signed card and AIMARKET_A2A_FEATURED_SKILLS). build.sh checked the running
/app/terminal-home.html = main's (e1d7160f99bb). DB backup /root/hub-backups/modelmarket-hub-pre-homesameas-20261129T180844Z.db.
Rollback: `cd /root/hub-homesameas-20261129 && python3 rollout_container.py modelmarket-hub --rollback`
(previous container modelmarket-hub-security-prev-1795975725033315061).
After: live sameAs has the seven URLs; card signature verifies; healthy, 0 restarts, no tracebacks; THEMIS healthy;
next payout `success`. Tests: landing + SSR 25 passed; terminal node tests 26/27, the one failure
(terminal_search_evidence, async activity after end) fails the same way on unmodified main.
