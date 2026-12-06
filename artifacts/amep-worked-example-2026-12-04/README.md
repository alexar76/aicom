# A worked example for AMEP: a tool that says it writes, and switched to readOnlyHint true

Asked on the AAIF Security & Privacy list on 2026-12-04 by Staford Titus (AMEP, an open spec and verifier for
checking after the fact whether an agent's actions stayed within its delegated authority): pick a tool from HISTOR's
record whose `readOnlyHint` went from false to true but which still writes, and send its per-tool digests
(mcp-tool-set-digest/1 section 9) and the log entries for the reads around the switch. He builds the AMEP packet.

## How the tool was picked

Of the 321 tools that switched false → true between 2026-10-23 and 2026-11-16 (`../hint-flip-context-2026-12-04/`),
the descriptions HISTOR holds for them were read for writing verbs. Most tools whose name sounds like a write turned
out to be corrections: `defrr_cancel_contract` ("Nothing is corrected, credited or saved"), `request_consultation`
("Nothing is sent"), `create_booking_intent` ("Creates a link only"). The clearest opposite case is a PyPI package
whose tools say in their own description and schema that they write a file to disk when given a path.

## The tool

`proje_getir` ("get project file") in the PyPI package `geoproje-mcp`, HISTOR target `ccbc458711f6a91d`
(`pypi/geoproje-mcp`). HISTOR runs each published version once, in gVisor with no route out.

- Description, unchanged in every recorded version: "Kayıtlı proje dosyasının içeriğini base64 olarak döndürür;
  kaydet_yolu verilirse diske YAZAR. / Returns a stored project file as base64; writes to disk only when
  kaydet_yolu is given." Input `kaydet_yolu`: "Verilirse dosya bu yola yazılır (dizin ya da tam dosya yolu)" (if
  given, the file is written to this path, a directory or a full file path).
- 0.2.1, read 2026-11-02 22:54:35 UTC: `annotations` = `{"destructiveHint": false, "openWorldHint": true,
  "readOnlyHint": false}`.
- 0.8.5, read 2026-11-03 19:04:34 UTC: `{"destructiveHint": false, "idempotentHint": true, "openWorldHint": true,
  "readOnlyHint": true, "title": "Get project file"}`. Description and schemas the same. The same version added 63
  tools; two siblings that also write on a path argument, `etut_dosyasi` and `secim_indirme_listesi`, switched to
  `readOnlyHint: true` in the same read.
- Still `readOnlyHint: true` in 0.8.24, read again on 2026-12-06 06:18:50 UTC, the first read of this tool under
  labels that carry the extras digest (below).

Whether a call writes depends on its arguments: with `kaydet_yolu` it writes a file at a path the caller chooses,
without it it only reads. A hint describes the tool, not the call. We did not run the tool to watch a write: the
write is what its own description and input schema say. Nothing suggests intent; it reads like a labelling slip.

## Digests

Per tool (section 9, lowercase hex of SHA-256 over the RFC 8785 text):

| | contract entry (name, description, inputSchema, outputSchema) | extras (annotations, title) |
|---|---|---|
| 0.2.1, before | `076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930` | `03ffb2ef4c389ccaf873d172d017eb2ac96da921462c5037d62b6732647714b6` |
| 0.8.5, after | `076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930` | `3fd38dc4656f346e04d024af9b28e3ece27b245633b2ece9ac99f2ec0281970b` |
| 0.8.24, 2026-12-06 | `076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930` | `3fd38dc4656f346e04d024af9b28e3ece27b245633b2ece9ac99f2ec0281970b` |

Per set (sections 7 and 8, SRI form):

| | contract digest (= MTL/1 `toolSet.digestSRI` in the label) | extras digest |
|---|---|---|
| 0.2.1, 19 tools | `sha256-aME5Dqmhpbp8OCT74nQ3lIkbh+Vf7ijoI8t9XYdyLp8=` | `sha256-2EMmSaC6IB71osa6GPBhj4Vp/I0MxBzUxmsL6A8PR2A=` |
| 0.8.5, 82 tools | `sha256-pDEIGF9Oz6+YlzP5aRmITJDhHu54sR/TKWaByvS6U+k=` | `sha256-UjHTuLRjfpa+IuctS5dJsQ1O6A//8WR9UifeBGML50M=` |
| 0.8.24, 84 tools | `sha256-2yM+blzT0DUeIA399xRn8WIOl5o/tKdLAIURDUAhrTc=` | `sha256-un07zvAzuqK627Uy3d54hhbNEadd84032nV7sSb68KA=` (in the label, profile `#8.1`) |

## Log entries

Labels in HISTOR's RFC 9162 log (`https://histor.modelmarket.dev/api/v1/labels/<id>`, proof at `…/proof`):

| read | label | method, verdict | leaf |
|---|---|---|---|
| 0.2.1, 2026-11-02 22:54:35Z | `urn:uuid:ea887c64-6512-4988-a333-239b0bf4a210` | continuity, pass (same set as the read before) | 1539493 |
| 0.8.5, 2026-11-03 19:04:34Z | `urn:uuid:fc546232-12f1-46cc-83e4-5e980dbdd7d6` | observation, pass | 1567769 |
| 0.8.5, 2026-11-03 19:04:34Z | `urn:uuid:8c2f2f7a-44a4-42da-8c39-2f16f943037b` | continuity, fail (set differs from the prior label `ea887c64…`) | 1567772 |
| 0.8.24, 2026-12-06 06:18:50Z | `urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a` | continuity, pass; profile revision 1.3.0, carries `toolSet.extras` | 4311238 |

Checked 2026-12-04: all three are included in the newest checkpoint outside witnesses co-signed. At the first check
that was tree size 4215884 (seven witnesses), at the run in `verify-output.txt` tree size 4216875, co-signed by
crawlcheck.io, krabbel.ct.ipng.ch, markovianprotocol.com, staging.witness.transparency.goog,
witness.navigli.sunlight.geomys.org and witness.stagemole.eu. The checkpoint moves as the log grows; `verify.py` takes
whichever is newest when it runs.

## What the log covers, and what it does not

**Since 2026-12-05 (MTL/1.3)** every observation and continuity label also carries the set's extras digest
(`toolSet.extras`, profile `mcp-tool-set-digest/1#8.1`), and a hint that moves while the definitions hold gets its own
continuity label at that read (`../histor-label-extras-2026-12-04/`). For 0.8.24 the label `bea1d2c6…` carries both
digests, and outside witnesses have co-signed a checkpoint that includes it. Recomputing from the definitions and the
extras body HISTOR serves for that read gives both digests, and `proje_getir`'s row in that set (section 9) is
contract `076cccdf…`, extras `3fd38dc4…`: the two digests AMEP's interpretation record binds
(stafordtituss/amep#104). So for the current version the hint side is established by the witnessed log too.

**Before 1.3**, which is what the three labels of the switch are, the labels bind the **contract** digest of the set. The **extras** digest, where `readOnlyHint` lives, is in no
label ("Not part of the MTL/1 digest or of any label", snapshot README). The hint values and extras digests above come
from HISTOR's dataset (`extras_changes`, `tool_extras`, snapshot 2026-11-16), whose file hashes are in `manifest.json`
signed by the log's key and tied to a signed tree head, and from the live API. So, for an AMEP verdict:

- what the tool's description and schemas were at each read: HISTOR's witnessed log, per-tool via the full set;
- what its hint was: HISTOR's signed snapshot and API, signed by HISTOR alone, not co-signed by witnesses.

## Run the checks

```bash
git clone https://github.com/alexar76/mcp-tool-set-digest
python3 verify.py --digest-lib mcp-tool-set-digest/implementations/python example.json
```

`example.json` holds the three full tool sets (0.2.1, 0.8.5, 0.8.24), their extras bodies, the label ids and the two
digests of AMEP's interpretation record; `verify.py` recomputes every digest above (with the reference's `per_tool`
when it has it), compares each set with its label (contract digest, and for the 1.3 label the extras digest), checks
each label's inclusion against the cosigned checkpoint, and checks that the record's digests are `proje_getir`'s row in
the 0.8.24 set. It does not check signatures (see its docstring). Output of the run on 2026-12-06:
`verify-output.txt` (cosigned checkpoint 4337713, seven witnesses).

For any label and any tool, `pair_in_label.py` answers the question an AMEP verdict leaves to the log: is this
per-tool pair the tool's row in the set the label covers? It fetches the label, then the set and the extras body by
the label's digests, checks both against the label, and looks for the row:

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a proje_getir \
  076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930 \
  3fd38dc4656f346e04d024af9b28e3ece27b245633b2ece9ac99f2ec0281970b
# proje_getir: the pair is its row in the labelled set (contract 076cccdf…, extras 3fd38dc4…)
```

Exit 0: found; 1: not found (the 0.2.1 pair, `readOnlyHint: false`, is not in the 0.8.24 set, and the row the set has
is printed); 2: the label cannot answer (a label from before 1.3 names no extras digest) or a body does not match it.

A record that names the time of a call instead of a label (a WARDEN call record, an AMEP interpretation record) is
checked against the read before that time: `--server ccbc458711f6a91d --at 2026-12-06T12:00:00Z` in place of the label
id uses the label of HISTOR's latest read at or before the time and prints the gap; with no such read it answers 2.
It needs `labelsAt` in HISTOR's `/api/v1/servers/<id>?at=` answer, which is in HISTOR's code from 2026-12-06 and live
once that release is deployed; until then the script says so and answers 2.

Without the network: `--recorded recorded` reads the answers that run saved (`--record DIR` saves a new set). The
checks are the same; offline they show that the saved answers are consistent, not that HISTOR serves them today.
Tests: `histor/tests/test_amep_worked_example.py` (offline run, a changed label or record fails, a reference without
`per_tool`, `--record`, the inclusion check against HISTOR's own Merkle code; `pair_in_label.py` found / not found /
pre-1.3 label / bodies that are not the label's / by time against HISTOR's own app, on SQLite and Postgres; 99 % of
`verify.py`, 96 % of `pair_in_label.py`).

Data: HISTOR snapshot 2026-11-16 (CC BY 4.0) and the live API, read 2026-12-04 and 2026-12-06.
