# Does a remote MCP server show the same tools to every protocol revision? (2026-12-24)

Owner 2026-12-24: «1 2 3 делай» (study 1 of three), then «продолжай исследования». The question: a client asks
for a protocol revision when it connects; does the tool list it gets back depend on that revision? Earlier
public notes had single cases (one vendor's `outputSchema` shown only to newer clients); no count over the
registry was found on 2026-12-24.

## Result

Of 29,019 remote servers read six times within a minute or two each, 218 (0.75%, on 202 hosts) returned a
tool list that depends on the revision the client asked for. A second pass two hours later read the same
218 again: 211 showed exactly the same pattern, 5 could not be read six times, 1 was unreadable, 1 showed
one list to all. Nine more servers change their list on every read, whatever the revision.

| | servers |
|---|---|
| in the sample | 30,198 on 26,731 hosts |
| first reading succeeded | 29,455 |
| all six readings succeeded | 29,019 on 25,725 hosts |
| same list in all six | 28,792 |
| list depends on the revision | 218 |
| list changes on every read | 9 |

For 155 of the 218 the tool-set digest differs (name, description, `inputSchema`, `outputSchema`), so a pin
or lock file made by a client on one revision does not verify for a client on another. For the other 63
only other members differ (`title`, `annotations`, `execution`, `icons`, `_meta`).

Which reading differs from the first (asked 2025-06-18), among servers that really answered the asked revision:

| asked | servers that answered it | list differs | share |
|---|---|---|---|
| 2024-11-05 | 22,552 | 53 | 0.24% |
| 2025-03-26 | 26,411 | 91 | 0.34% |
| 2025-11-25 | 22,136 | 13 | 0.06% |
| 2026-07-28, no handshake | 8,197 | 122 | 1.49% |

What differs (servers; one server can be in several rows; `summary.json` has the split by reading):

| difference from the 2025-06-18 list | servers |
|---|---|
| `outputSchema` absent (older revisions: 2024-11-05, 2025-03-26) | 87 |
| `title` absent (same) | 53 |
| `execution` absent (2026-07-28) | 52 |
| `annotations` absent (2024-11-05) | 22 |
| only the `$schema` value of `inputSchema` differs (draft-07 to 2020-12, under 2026-07-28) | 26 |
| `inputSchema` differs otherwise | 22 |
| `outputSchema` differs (17) or only its `$schema` value (14) | 30 |
| the set of tools differs | 12 |
| `description` differs | 9 |

Most of it follows the specification's own history: `outputSchema` and `title` came with 2025-06-18,
`annotations` with 2025-03-26, `icons` and `execution` with 2025-11-25, and the server software leaves out what
the asked revision did not have. Under 2026-07-28 the changelog explains the rest: tasks moved out of the
core protocol (so `execution` goes), schemas may use any JSON Schema 2020-12 keyword (the `$schema` value
changes), and `structuredContent` may be any JSON value (some `outputSchema` lose their `{"result": ...}`
wrapper). The 12 servers with a different set of tools (11 of them with a different number) are not
explained by that: for example one shows 57
tools when it settles on 2025-06-18 and 3 when it settles on 2025-11-25, another 33 against 15 under
2024-11-05, and nine show a different set without the handshake (`servers.tsv`).

Two side counts of the run:

- 8,249 of 29,157 servers (28.3%, 7,285 hosts) answered `server/discover` and were read without a handshake.
- Asked for 2024-11-05, 22,552 of 29,019 servers answer 2024-11-05 and the rest answer another revision;
  for 2025-03-26 it is 26,411, for 2025-11-25 it is 22,136.

## The next morning (second run, 25 December)

The whole sample was read again on 25 December from 05:16:54 to 07:33:08 UTC, eight hours after the first run:
the same 30,198 targets, the same script and reader image, the same limits (container
`histor-revstudy-day2-20261225`). `compare_days.py` classes both days by the same rules and writes `days.json`.

| | first run (24 Dec evening) | second run (25 Dec morning) |
|---|---|---|
| all six readings succeeded | 29,019 | 29,174 |
| list depends on the revision | 218 | 224 |
| list changes on every read | 9 | 10 |

- Of the 218 servers of the first run, 216 depend on the revision again, all 216 with the same pattern of agreeing
  readings, and 203 of them with the very same lists in all six readings. One was unreadable and one showed one list.
- The second run counts 8 servers the first did not: 5 showed one list to all readings the evening before, 3 could
  not be read six times then.
- Among the 28,883 servers read six times on both days: 216 on both, 1 only on the first, 5 only on the second.
- Shares by asked revision on the second day: 0.24% (55 of 22,697), 0.34% (91 of 26,558), 0.06% (13 of 22,192)
  and 1.51% without a handshake (124 of 8,217).
- Of the 9 servers that changed on every read, 8 did so again.

Second-run files: `run2/readings.jsonl.xz` (uncompressed sha256 `e79b2e8b…f504ad5`, equal to the host's file) and
`run2/differing.jsonl.xz` (the lists of 238 servers; the host keeps it as gzip, sha256 `b3641ae1…f55a3e93`). The
targets are `run/targets.tsv`. On the host: `/root/histor-revstudy-20261224/out-day2/`.

## Details (`details.py`, `details.json`)

- **The 12 servers with another set of tools.** In three, every tool missing on the handshake-free path carries MCP
  Apps metadata (`_meta.ui`), ten tools in all; in two of the three other tools with a view stay listed. One lists
  three more tools, each with `execution`, under 2025-11-25 only; one lists one more tool (for waiting on a result)
  without the handshake. One lists four of its twenty tools under other names without the handshake. One listed 57
  tools under 2025-06-18 and without the handshake and 3 under the other three revisions, and one set to every
  reading in the second run. Five (two on one host) list fewer or more tools with no member that tells why: 5 of 18
  and 4 of 5 without the handshake, 15 of 33 for 2024-11-05, four extra and eight fewer without the handshake.
  Eleven of the twelve showed the same sets in all six readings of the second run.
- **Schemas.** Under 2026-07-28, 11 servers drop the `{"result": ...}` wrapper from `outputSchema`. For the two
  oldest revisions the commonest change is `additionalProperties` left out of `inputSchema` (4 and 5 servers).
- **Descriptions.** 9 servers (8 under 2026-07-28, 1 under 2024-11-05). The edits follow the revision: a
  per-session limit is not mentioned where there are no sessions, a sentence about an app view becomes one about
  returned data, a JSON-RPC error code becomes a tool error.

## Method

- Sample: `targets.sql` on HISTOR's database (read-only, 2026-12-24): remote servers, not delisted, last read
  successfully on or after 2026-12-22, at most 20 per host (the 20 smallest `md5(id)`). 30,198 servers,
  `run/targets.tsv`, sha256 972324becdfcd76825c750b2d0e67122d53284cb7d0b19c03ea915ce18baa3ea.
- Six readings per server, one after another, under a per-host lock: A 2025-06-18, B 2024-11-05, C 2025-03-26,
  D 2025-11-25, S (HISTOR's ordinary reading: `server/discover`, then no handshake if the server answers
  2026-07-28, else `initialize` with 2025-06-18), A2 2025-06-18 again. If A fails the server is left.
- A2 is the control: a server whose A and A2 differ changes by itself and is counted apart, not as
  revision-dependent.
- The reader is HISTOR's own (`histor.mcpclient.McpReader`, image `histor-log-v2:01428-20261224`), with its
  User-Agent, its robots.txt rules and its limits. The only thing changed is `protocolVersion` in
  `initialize`. It lists tools and calls none.
- Two digests per reading, the ones HISTOR publishes: the tool-set digest and the digest of the other members.
  Tool lists are kept only for servers whose readings disagree.

## Run

- Host histor-new, container `histor-revstudy-20261224` (1.5 GB, 2 CPUs, low CPU weight, 20 workers), beside
  the live HISTOR, which kept answering. 2026-12-24 21:01:28Z to 23:17:18Z (2 h 16 min), no error line in the log.
- Second pass: container `histor-revstudy-confirm-20261225`, the 232 servers whose readings disagreed in any
  way, 23:21:07Z to 23:23:25Z, `run/confirm/`.
- First reading failed for 743 servers: 192 names no longer resolve (177 of them under
  one domain), 154 robots.txt unreachable, 131 HTTP 429 (102 on workers.dev), 29 disallowed by
  robots.txt, the rest HTTP errors and timeouts (`summary.json`, `unread_by_status`).
- 436 servers were read by A but not all six times, 318 of them because of HTTP 429 on a later reading. In 5
  of the 436 the readings that did succeed disagree; they are not counted in the 218.

## Limits

- Two runs eight hours apart, one vantage point, public unauthenticated endpoints only. Servers that need credentials (about
  15,000 registry entries) are not in the sample.
- At most 20 servers per host, so large multi-tenant hosts weigh less than in the registry.
- Six readings take from a few seconds to two minutes; a server that changed its list for another reason
  exactly between two readings and not between A and A2 would be counted as revision-dependent. The second
  pass bounds this: 211 of 218 repeat the same pattern, and 216 of 218 the next morning.
- The digests do not see the order of tools.
- Why a given server answers differently is read from the specification, not asked of its authors.

## Files

- `revision_study.py`: the runner, byte for byte the file that ran (sha256 df624a9b...960ae2d5).
- `targets.sql`: the sample query.
- `run/readings.jsonl.xz`: one line per server (30,198), six readings each: status, negotiated revision, pages,
  milliseconds, both digests, tool count. sha256 of the uncompressed file
  60555a3ba4f6b8142710fa61e15a7807924b5a540354d177a4c723c52b280cbb.
- `run/differing.jsonl.xz`: the tool lists of the 232 servers whose readings disagree (sha256 uncompressed
  0632e3f8be560766cc2bbd3c87a76c1efc855d0e363c87935927e49ca83578dd; on the host it is gzip).
- `run/confirm/`: the same three files of the second pass.
- `analyze.py`: folds all of it into `summary.json` and `servers.tsv` (the 218 servers: which readings agree,
  negotiated revisions, tool counts, what differs). `python3.12 analyze.py` reproduces both.

The originals stay on histor-new in `/root/histor-revstudy-20261224/` (123 MB with the second run: `out/`,
`out-confirm/`, `out-day2/`, the script and the target lists). The three stopped study containers and their empty
anonymous volumes were removed on 25 December 2026 07:46 UTC on the owner's word; the image stays.

- `compare_days.py`, `days.json`, `run2/`: the second run of 25 December and its comparison with the first.

- `details.py`, `details.json`: the tool sets, schema paths and description changes named above.

- The reading repeats on the 24th of each month at 21:00 UTC on the HISTOR host: `scripts/ops/histor-revstudy/`
  (owner 2026-12-25), one line a run in `/var/lib/histor-revstudy/monthly.jsonl`.

## Publication

Scheduled on 25 December 2026 (owner: yes to the blog and DEV.to, and «Да, с адресами» to the data): blog post
`modelmarket-blog/posts/218-mcp-servers-show-a-different-tool-list-depending-on-the-protocol-revision-you-ask-for/`,
5 January 2027 07:50 UTC, and DEV.to article 5364142 at 08:00 UTC. Public beside the post: `servers.tsv`,
`summary.json`, `run/` and `run/confirm/` as here, copies of `revision_study.py` and `analyze.py`, `data.json` (the
counts, built by the post's `make_data.py`), the figures and their script.

One difference from this folder: in the published `run/targets.tsv` and `run/readings.jsonl.xz` four of the 30,198
addresses have the value that looks like an access token replaced with `REDACTED` (two `?token=` addresses on
notesupreme.com, one path token on match.esqcopilot.com, one on nirmata.tridan-ai.com). None of the four is among the
218, and `analyze.py` on the published files writes the same `servers.tsv` and the same counts. The files here are
as read; the sha256 values above are theirs, not the published copies'.
