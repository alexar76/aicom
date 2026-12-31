# Version lab

**Next on the laptop:** three studies, prepared on 2026-12-28: [`studies/README.md`](studies/README.md). `pack.sh` now makes
their archive; the instruction of the first two experiments stays in `LAPTOP.md` for the record.

Two pilot experiments on a spare Windows laptop, prepared on 2026-12-26. HISTOR says when a tool definition changed;
these ask what a change means.

1. **Same tool list, other behaviour.** 300 package releases from HISTOR's log whose tool list stayed the same
   (`pairs-pilot-300.jsonl`; 247 npm, 53 PyPI, one per package, seed 20261226). The old version runs twice, the new one
   once, in HISTOR's own gVisor sandboxes inside a VMware machine. `setup.sh` prepares the machine, `lab.py` drives it.
2. **An edited description, another choice.** 197 description edits from live servers, one per domain, same tool names
   and schemas, edits of numbers and dates only left out (`edits.jsonl`). DeepSeek wrote four requests per edit without
   naming the tool: two where the tool fits, two near its edge. `drift.py` asks a model each request twice with the old
   list and twice with the new one, and never executes a tool.

`LAPTOP.md` was the instruction in the archive for the laptop (as `CLAUDE.md`).

## First result, DeepSeek, 26 December 2026

`deepseek-flash`, reasoning off, temperature 0, 3,152 calls, no errors. 788 requests on 197 edits.

| | after the edit | by itself | difference |
|---|---:|---:|---:|
| another tool, or none | 4.1 % | 1.8 % | +2.2 points |
| another tool or other arguments | 13.6 % | 7.3 % | +6.3 points |

Steady change (both old runs agree, both new runs agree on another tool): 19 requests in 15 edits. The same pattern
between the two pairings that mix old and new, which only noise can make: 2 and 2.

Limits: one model; the requests are written by a model that saw both wordings, half of them near the tool's edge, so
the rate is for such requests and not for everyday traffic; most of the changes seen are improvements, not attacks.

## On the laptop, 27 and 28 December 2026

Both experiments ran; files, numbers and what to make of them:
[`artifacts/version-lab-laptop-2026-12-28`](../../../artifacts/version-lab-laptop-2026-12-28/README.md). With 22 sandboxes
at once the home line broke 277 of 900 installs, and the kit kept them as results. Since then:

- `setup.sh` takes at most 4 sandboxes unless `SLOTS` says otherwise;
- an install or a registry lookup broken by the network, and a start that timed out, goes to `retries.jsonl` and is run
  again in the same run with half as many sandboxes; the third failure is kept as the result, with `tries: 3`;
- `run` on a results file of the first kit picks up its broken installs too;
- `bench` says so when installs break, with the command for fewer sandboxes;
- Docker's `buildx` is installed: without it a build with `--pull` hung on the laptop (docker.io 29.1.3).

The retry rule is tested in `test_lab.py`, also against both recorded runs (0 of 900 on the servers, 281 of 900 on the
laptop). The changed kit ran in a throw-away Ubuntu 24.04 under Docker on 2026-12-28, not in VMware yet.

## Tested

- `setup.sh` on a clean Ubuntu 24.04 under Docker on an Apple M4: images built, every isolation check `ok`; then
  `bench` (24 of 24 observations, about 306 an hour with four sandboxes) and `run` with `pack` on two pairs. On ARM the
  recorded runs start only without five call names that exist on x86 alone (open, creat, rename, link, symlink); that
  was changed in the test machine, not in the kit, which is for x86. `check` now also starts a recorded program.
  Not tested in VMware on x86.
- `drift.py` against DeepSeek, LM Studio and Ollama.
- Docker 29.1.3 of Ubuntu 24.04 writes `nameserver invalid IP` from the `dns` key of `daemon.json`; the kit lets image
  builds reach the machine's own name server instead.
