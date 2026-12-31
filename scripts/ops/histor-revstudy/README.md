# histor-revstudy: the protocol-revision reading, every month

Owner 2026-12-25: «Да, раз в месяц». The study of `artifacts/protocol-revision-study-2026-12-24/` (does a remote MCP
server list the same tools to clients of different protocol revisions?) as a job on the HISTOR host, so the count
becomes a line a month while clients move to the handshake-free revision.

| Where (host histor-new) | What |
|---|---|
| `/usr/local/lib/histor-revstudy/` | `monthly.sh`, `monthly.py`, `revision_study.py`, `analyze.py`, `targets.sql` (copies of this folder) |
| `/var/lib/histor-revstudy/runs/<date>/` | `run/` (readings, differing lists, targets, the second pass, all xz), `summary.json`, `servers.tsv`, and the `analyze.py` and `revision_study.py` that made them |
| `/var/lib/histor-revstudy/monthly.jsonl` | one line a run: servers read six times, how many depend on the revision, the shares by asked revision, and how the previous run's servers look now |
| `histor-revstudy.timer` | the 24th of each month at 21:00 UTC (the day and hour of the first run); the service retries a failed run every 30 minutes, up to 4 times, and takes it up where it stopped |

`revision_study.py` and `analyze.py` are the study's files unchanged, so the numbers stay comparable with the article
of 5 January 2027. `monthly.sh` says what a run does; about 2 h 20 min, 1.5 GB and 2 CPUs at low weight beside the
live log, about 10 MB kept per run.

- Look: `ssh histor-new 'tail -2 /var/lib/histor-revstudy/monthly.jsonl; systemctl list-timers histor-revstudy.timer'`.
- It reads with the image the log container runs at that moment and asks the log's database for its targets, both
  by container name (`histor-log-v2-log-1`, `histor-log-v2-db-1`). After a log switch or a host move put the new
  names in `/etc/default/histor-revstudy` (`LOG_CONTAINER=…`, `DB_CONTAINER=…`); until then the run fails loudly.
- `targets.sql` reads the `targets` table (`endpoint`, `delisted`, `last_ok`); a migration that renames them needs
  the query changed here.
- A trial beside the real data: `ROOT=/var/lib/some-trial LIMIT=1200 NAME=histor-revstudy-trial monthly.sh`. It needs
  enough targets for a few to differ (the second pass and the analysis expect some): 1,200 gave 13.
- Stop: `systemctl disable --now histor-revstudy.timer`. Remove: the two unit files and `/usr/local/lib/histor-revstudy`.
  `/var/lib/histor-revstudy` is study data: it stays.

Installed 2026-12-25 09:11 UTC; next run 2027-01-24 21:00 UTC. Before that: the target query returned 30,095
servers; a trial of the whole flow on 1,200 targets in its own folder took 8 minutes (13 depend on the revision, all
13 again in the second pass), left no container or volume behind, and its folder was removed. The first line
(2026-12-24: 218 of 29,019) was made by `monthly.py finish` from copies of the first run's files; its `servers.tsv`
equals the study's, and `/root/histor-revstudy-20261224/` keeps the originals. Rules pinned by
`tests/test_histor_revstudy_monthly.py` (Python 3.10 or later, as `analyze.py` needs).
