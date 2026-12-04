# What else moved when a tool switched readOnlyHint (HISTOR snapshot 2026-11-16)

Asked on the AAIF Security & Privacy list on 2026-12-04, about the counts in
https://modelmarket.dev/blog/the-ai-sdks-mcp-drift-check-doesnt-hash-readonlyhint/ (321 tools on 78 servers switched
`readOnlyHint` false → true between 2026-10-23 and 2026-11-16, 524 on 189 true → false):

1. Is a switch counted between two reads of the same server version, or across version changes?
2. Of the 321, how many changed their description or input schema at the same time?

## Run it

Python 3.9 or newer, no packages. Four files of the snapshot (186 MB); their hashes are in the signed
[manifest.json](https://histor.modelmarket.dev/datasets/2026-11-16/manifest.json):

```bash
for f in servers changes extras_changes package_observations; do
  curl -sSO https://histor.modelmarket.dev/datasets/2026-11-16/$f.jsonl.gz
done
python3 hint_flip_context.py . > false_to_true.json
python3 hint_flip_context.py . 2026-10-23T18:22:44Z 2026-11-16T06:29:45Z true_to_false > true_to_false.json
```

Run as printed on 2026-12-04 (files checked against the manifest); the outputs are in this folder. The selection of
moves is the article's `blind_spots.py` rule, and the totals come out the same: 321 / 78 and 524 / 189.

## Answers (false → true, 321 tools, 78 servers)

**1. Between two consecutive reads of the same server, whatever the version.** A remote server is read on a schedule,
so two reads can share a version; an npm or PyPI package is read once per published version, so for a package a
switch always crosses a version. 284 of the tools are on remote servers, 37 in packages.

| first switch of the tool | tools | servers |
|---|---|---|
| remote, same reported server version on both sides | 217 | 28 |
| remote, different reported version | 17 | 12 |
| remote, annotation-only read: the snapshot has no version for it | 50 | 17 |
| package, different package version | 30 | 17 |
| package, runs before versions were recorded (2026-10-26) | 7 | 5 |

The remote version is what the server reports about itself (`serverInfo.version`) in the changes row of that read;
such a row exists only when the contract moved too. The same reported version is not proof the code did not change.

**2. In the same read** (the changes row of the same server at the same time names that tool, with the field):

| | tools | servers |
|---|---|---|
| description or input schema of that tool changed too | 55 | 47 |
| of which description | 52 | 45 |
| of which input schema | 36 | 31 |
| the hint alone, for that tool | 254 | 28 |
| … only its title moved with it | 4 | 3 |
| … another tool of the server changed in that read | 204 | 12 |
| … nothing in the contract of any tool moved | 50 | 17 |
| not known: that read compared tool names only (one side could not be digested) | 12 | 5 |

**One server dominates.** 168 of the 321 tools are one remote server in one read (2026-11-02, 168 tools set to read-only at
once; reported version 2.0.0 on both sides; one tool added and one modified in the same read). Without
it: 153 tools on 77 servers, 55 with a description or input-schema change, 86 with the hint alone, 12 not known.

**The other direction** (true → false, 524 tools, 189 servers, `true_to_false.json`): 341 tools (122 servers) changed
the description or input schema in the same read, 343 (124) anything in their contract; 161 (71) the hint alone; 20
(8) not known. Removing a read-only claim mostly comes with a real change; adding one mostly does not.

## Limits

The article's: one unauthenticated client from one address, a change that came and went between two polls is missed.
"Same read" is the unit: a description edited one read earlier or later is not counted as "the same time".
