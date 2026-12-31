# WARDEN 0.45.0: the package is checked before the server starts

```bash
npx -y @aimarket/warden@0.45.0 scan      # check the servers in your client configs
npx -y @aimarket/warden@0.45.0 protect   # plan exact, checked versions for them; --apply writes, --undo goes back
```

`npx -y some-mcp` runs whatever was published last. A hijacked release has done its work before there is a tool
description to read, and until now WARDEN started it first and judged its tools afterwards.

**What happens now before anything starts**
- A release younger than three days waits. `scan` names the newest one that is old enough, `wrap` starts it.
- A version that was taken down, a project that PyPI has quarantined or npm has emptied, and a package on the list of
  malicious packages do not start. A name nobody has registered is reported, and so is a line from which WARDEN cannot
  tell what starts.
- The list is today's: HISTOR rebuilds it every hour from OpenSSF malicious-packages and OpenSourceMalware.com and signs
  it. Everybody downloads the same file, so the server does not learn which packages you run. Without it, the list in the
  package is used and the report says so.

**`warden-mcp protect`** writes the checked version, and a date that holds its dependencies, into the configs of Claude
Code, Claude Desktop, Cursor, VS Code and Windsurf. Only the launch lines change; comments and formatting stay, and `--undo` takes back one
`--apply` per call. The same in the browser: https://warden.modelmarket.dev/pin/

**In CI nothing new blocks by surprise.** `scan --no-launch` and the GitHub Action start nothing, so an unpinned line whose
newest release is too new gets a note. An exact version that is too new fails the check. Inputs: `min-release-age`,
`min-release-age-exclude`.

**What to expect after the upgrade.** `scan` and `wrap` now ask npm and PyPI for the publication date of each package and
download the malware list (about 2.4 MB, at most every six hours). `--min-release-age 0` turns the wait off,
`--no-malware-update` the download, `WARDEN_OFFLINE=1` both requests. Packages from your own registry are never asked about
at the public one.

**What it does not do.** Waiting helps against what others find in that time: of 46 npm packages with `mcp` in the name that
look hijacked, 35 were listed within three days and nine took two weeks or longer. The date holds dependencies, it does
not judge them. Method, rows and transcripts: `docs/evidence/before-start-2026-12-26`. Guide: `docs/protect.md`.

**Also in this release**, prepared as 0.44.0 and not published before: `scan --histor-offline` compares your tool lists
with HISTOR's signed daily file on your machine; `openwebui setup --trace-mcp-calls` and `gateway trace`; escapes in tool
descriptions are also read as spaces (ruleset 26); servers with many `tools/list` pages are no longer refused.

The full text is in the [CHANGELOG](https://github.com/alexar76/warden/blob/v0.45.0/CHANGELOG.md).
