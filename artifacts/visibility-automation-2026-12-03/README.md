# Automatic visibility steps of 2026-12-03: the watcher for «вжик» and the monthly Kaggle version

Owner, 2026-12-03: hand the mention watcher, the check of outside integrations and the stale-listings watcher to the
Multica agent «вжик»; «Kaggle: давай сделаем». The HISTOR pages of the same day are in
`../histor-pages-release-2026-12-03/`.

## Outside signals for «вжик» (attested)

Code: `multica/signals-watch/` (main eface2702 and after). Installed by hand, as the other agents' tools were:

- `/opt/aicom-signals/collect.py` (root 644), state `/var/lib/aicom-signals/state.json` (root 700);
- `aicom-signals-collect.service` and `.timer` in `/etc/systemd/system`, daily 07:40 UTC, enabled;
- facts in the agents' tools folder, `…/multica_daemon_home/_data/tools/signals/{facts.md,facts.json}` (root-owned:
  an agent reads them and cannot change them — checked);
- autopilot «Внешние сигналы» `54080e3d-a416-4f8b-baa1-f251740102d9`, agent вжик, schedule `10 8 * * *` UTC, run
  prompt = `instructions.ru.md`. The agent's sandbox, egress allowlist and credentials were not touched.

First run 12:26 UTC: every source answered; baseline recorded (`first-facts.md`): GitHub 55 followers, 21 stars,
8 forks; DEV.to 92 / 229 / 100; 8 API answers, 9 addresses and one outside page (minia2a.uk) checked, no breakage;
seven listings behind — the official MCP registry shows warden 0.40.0 (npm 0.42.0), histor 0.12.0 (PyPI 0.13.1),
aimarket-hub 3.22.4 (PyPI 3.22.6), and the GitHub releases of warden, histor, aimarket-hub and aimarket-mcp are
v0.40.0, v0.7.0, v3.19.0 and v0.6.4. Publishing those is the colleague's.

Test task MY-162 (manual trigger, 25 s): the agent read the facts and answered in the asked form, sent no Telegram
(nothing new on a first run). It wrote "no stale listings" although seven are behind and merely not new; the prompt
now asks for "no new ones; N behind in all". The corrected prompt has not been seen in a run yet: the first scheduled
one is 2026-12-04 08:10 UTC.

Not in it yet: referrers from our web hosts' nginx logs (the source that found the day's news). The collector takes
per-host summaries from `SIGNALS_REFERRER_URLS`; nothing publishes them.

Remove: `systemctl disable --now aicom-signals-collect.timer`, delete the two unit files, `/opt/aicom-signals`,
`/var/lib/aicom-signals` and the `tools/signals` folder; `multica autopilot delete 54080e3d-…` in the daemon.

## Kaggle (HISTOR host)

The dataset `alexar76/histor-mcp-tool-definitions` was public with one version of 2026-10-21 (13 downloads,
38 views). `histor/deploy/upload_kaggle.sh` is installed as `/usr/local/sbin/histor-upload-kaggle`; its config is
`/etc/histor-kaggle/{dataset,access_token}` (root 600; the token file was copied from the owner's machine, never
printed, and the client is given its path); its client lives in `/opt/histor-kaggle/venv` (kaggle 2.2.4 and six,
which that release imports without declaring). `/usr/local/sbin/histor-export-dataset` is the repository's
`export_dataset.sh` again, now starting the upload as its own unit for the first snapshot of a calendar month;
the copy from before is `/root/histor-kaggle-20261203/histor-export-dataset.before`.

First real run (`kaggle-first-upload.log`): snapshot 2026-11-30, twelve files, 7.3 GB for the largest, uploaded in
four minutes. Kaggle shows version 2 since 12:21 UTC (5.9 GB). The next run is automatic: December's first snapshot
(about 2026-12-07) becomes version 3, a week after this one; after that, one version a month.

Remove: delete `/usr/local/sbin/histor-upload-kaggle`, `/etc/histor-kaggle`, `/opt/histor-kaggle`; put
`histor-export-dataset.before` back.

## Checked, not changed

- Google: `modelmarket.dev` (with its subdomains), `magic-ai-factory.com` and `pingblip.com` carry a
  `google-site-verification` TXT record; `attestedmemory.net` and `independentai.network` do not. What is inside
  Search Console (sitemaps, coverage) and whether Bing imported the sites cannot be seen from outside; the app's
  browser is not signed in to Google.
- Catalogues read by script only where they allow it: Socket, Glama and LobeHub answer scripts with a challenge, so
  the "Socket shows 0.5.0" of the morning's list came from a search summary and is not confirmed.
