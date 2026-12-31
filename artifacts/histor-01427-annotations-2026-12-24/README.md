# HISTOR 0.14.27: the baseline carries a digest of tool annotations · 24 December 2026 UTC

Owner: «Да, добавь» (to "add a fingerprint of tool annotations to the baseline file").

## Why

The tool-set digest covers `name`, `description`, `inputSchema` and `outputSchema`. `readOnlyHint` and
`destructiveHint` are outside it, and they are what a client uses to decide whether to ask a person before a call. A
server that shows one caller other hints than it shows the public still compared as `same`.

LiteLLM, the first gateway the file has a script for, has this open on its own side: issue 44093 of 1 October 2026
("MCP tool pin ignores annotations and outputSchema, so readOnlyHint can flip to destructive with no drift") and pull
request 58803 of 15 December ("pin tool title, annotations, output schema, and icons"). We did not write there: nobody
asked us.

## What changed

- `histor/histor/extras.py`: `annotations_object`, `annotations_digest`. SHA-256 over the RFC 8785 text of
  `{"tools":{<name>:{"annotations":<value>}}}` for the tools that carry the member; `None` when none does; `ValueError`
  when a cap left tools out of the stored extras or a value has no RFC 8785 text. It is section 8 of
  mcp-tool-set-digest/1 with every other extra member left out, and it does not depend on the log's extras scheme
  (log v2 writes its extras digests in the `legacy` form).
- `histor/histor/baseline.py`: each row of this log's own readings carries `annotationsDigest` (a digest or `null`);
  rows without a record have no such member. The header describes it. Type stays `histor.baseline/v1`.
- `histor/clients/python/histor_baseline.py`: `annotations_digest(tools)`; `check()` adds `annotations`
  (`same`, `different`, `not-recorded`) beside `match: same`; the command line prints `different-annotations`, exits 1
  and does not pin that server in LiteLLM.
- `histor/deploy/baseline-page/index.html`: the answer, the limit and the format.
- Not changed: WARDEN's reader (`warden/src/histor-baseline.ts`) ignores the new member; WARDEN has its own lock on
  hints.

## Checks

- HISTOR's whole suite on SQLite and PostgreSQL: 2,413 passed, 9 skipped.
- Trial file from the new image on the production database, written into the kit's own folder before any switch:
  71,992 rows, 8.6 MB (7.4 MB before), 43 seconds (about 10 before), inside the job's 1 GiB.

  | Rows | Remote | Packages |
  |---|---:|---:|
  | with an annotations digest | 26,692 | 5,506 |
  | read, no tool carries annotations (`null`) | 8,704 | 11,081 |
  | this log's reading, no record (cap or no RFC 8785 text) | 11 | 6 |
  | the first log's reading (`log: predecessor`), no record | 1,507 | 18,485 |

  So 62 % of the 51,983 sets this log has a record for carry annotations.
- The new client against six live servers and that file: Context7, DeepWiki, Hugging Face, Exa, Microsoft Learn and
  AWS Knowledge all `same` with annotations `same`; five of the six carry annotations on every tool.

## Rollout

Kit: `v2.sh build | switch | rollback`, on `01426-20261223` (`47c30920…`) with four files from main. The running files
and the published page, client, job script and units equalled main before the change (`live.sha`).

| Step | UTC | Result |
|---|---|---|
| build | 24 Dec 07:42 | `histor-log-v2:01427-20261224` `c44bee9f…` on histor-new, kit `/root/histor-01427-annotations-20261224` |
| switch | 24 Dec 07:46 | health 0.14.27, checkpoint 401,962 → 401,971; `/mcp-statistics` 0.29 s right after |
| MOMUS | 24 Dec 07:46 | rebound from `47c30920…` to `c44bee9f…` |
| page and client | 24 Dec 07:47 | `index.html` and `histor_baseline.py` installed beside the file, equal to main; the previous two in the kit's `before/` |
| file | 24 Dec 07:47 | `histor-baseline.service` run by hand: 71,992 rows, 8.6 MB, read back by the published client |

Read as a stranger afterwards, in an empty folder with the two Python files fetched from the site:
`check https://mcp.context7.com/mcp` answers `same`; Hugging Face answers `same` with annotations `same`, and with one
`readOnlyHint` flipped in the list it answers `same` with annotations `different`.

The way back: `./v2.sh rollback` in the kit and the MOMUS rebind, the two files from `before/`, then
`systemctl start histor-baseline.service`. A file written by 0.14.26 has no `annotationsDigest`, and the new client
then answers `not-recorded`.
