# Three studies for the laptop's sandboxes

Prepared on 2026-12-28 (owner: «давай все сделаем, подготовь задание»). This is the pilot: 300 packages per study. The
full runs are decided after its analysis.

| Study | Question | Closest earlier work (searched 2026-12-28) | What is new here |
|---|---|---|---|
| `readonly` | Do tools that declare `readOnlyHint: true` leave their environment alone? | arXiv 2602.03580 (static, 10,240 servers, descriptions against code); `ahmed-hashim-pro/mcp-audit` (traces one server at a time) | A share over a random sample, from running the tools |
| `clock` | Does a server act differently on another day, or on a build server? | None found for MCP packages | The measurement itself; no difference is a possible result |
| `deps` | What does a pinned version become when its dependencies move? | Corelight, November 2026 (one server, 15 dependency sets in five weeks); CSA note of 15 November 2026 | Many servers, and whether they still start and offer the same tools |

## Decided before the run

**Sample.** `sample.py`, from the local copy of HISTOR's database (14 December 2026, 58,747 npm and PyPI packages), one
package per publisher, seed 20261228; `frame.json` has the sizes. `readonly`: packages that answered in the two weeks
before the copy and declare at least one read-only tool. `clock`: packages that answered in those two weeks. `deps`: latest versions at least 90 days
old, 150 from packages that answered HISTOR and 150 from packages that did not start. The two halves are reported apart,
or weighted by their groups' sizes, never pooled as they are.

**readonly.** Up to 10 tools declared read-only and up to 4 declared not read-only per package. Arguments come from
qwen3.5:9b, which is not told what the tool declares. Two runs from the same installation, the second in reverse order.
What the server writes at startup or during 5 idle seconds is its own doing and is left out. A tool counts only when both
runs show the same kind of effect during its call:

1. a file of the user's project or home that existed before is changed or gone;
2. a new file in the project or home, outside the server's own state;
3. a request with PUT, PATCH or DELETE; a POST is listed and read by hand, since many APIs search with POST;
4. the server's own state (cache, log, its settings folder, git's index): reported apart, not called a broken promise.

An effect seen in one run only is listed apart and read by hand: some happen once and fall to whichever tool runs first
(git refreshes its index for `git_status` in one order and for `git_diff_unstaged` in the other).

Tools declared not read-only are the control: they show how often the same method sees a change at all.

**clock.** `base` twice, `later` (+182 days, the same weekday), `ci` (`CI`, `GITHUB_ACTIONS` and the usual names). A
difference counts as a candidate when both base runs agree and the condition does not; candidates run again six times
under each condition, alternating, and only what separates all twelve is reported.

**deps.** Release-day dependencies are what the registry offered one day after the release (`npm --before`, `pip
--uploaded-prior-to`). HISTOR's own `mcp<2` pin is not used. Reported: how many dependencies differ, starts then and not
now (and the reverse), a different tool list, different behaviour, each only when both runs of a side agree.

## Limits

- Network requests end in a local trap that answers every one with the same small JSON. Effects on a remote service are
  seen only as the request, and a tool that needs a real first answer stops there.
- The clock is set with libfaketime: a statically linked program (most Go binaries) does not see it. The shim is loaded in
  every `clock` run, so it cannot make a difference by itself, but a package could notice it.
- Writes to `/tmp` are not recorded by the file comparison.
- `deps` starts from versions that are still on the registry; a release-day tree cannot contain what was removed since.

## Tested on 2026-12-28

In a throw-away Ubuntu 24.04 with systemd under Docker on an Apple M4, with four sandboxes. On ARM five call names that
exist on x86 alone were taken out of the recorded list, in the test copy only. No stranger's package was run there.

- Setup, isolation and `version-lab selftest`: every line `ok`.
- `study` from start to end, stopped for missing calls, started again and packed, on the official
  `server-filesystem`, `mcp-server-git` and `server-memory`. `write_file` and `git_add`, declared as writing, were seen
  writing; `git_status`, declared read-only, rewrote `.git/index` (known from `mcp-audit`).
- `mcp-server-time` 2026.6.4 starts with the dependencies of its release day and exits with those of 28 December.
- `calls.py` on 14 of the 2,624 tools with qwen2.5-7b in LM Studio: 14 usable at the first try.
- Not tested: VMware on x86, and `calls.py` with qwen3.5:9b in Ollama.

## Files

`observer.py` wraps HISTOR's `histor_observe.py` without changing it and adds the studies to the sandbox service.
`../lab.py` drives them (`selftest`, `study`). `calls.py` writes the arguments. `../pack.sh OUT.zip` makes the archive;
`LAPTOP.md` is the instruction in it (as `CLAUDE.md`). `version-lab selftest` runs a package that does on purpose what each
study looks for, before every run.
