# Mystery shopper refused by WARDEN as `private_text`: cause and fix, 2026-12-10

Owner: «почему warden блокирует вызовы? это правильно?» → «Покупателя и WARDEN».

## What happened

The Multica autopilot «Тайный покупатель: проверка рынка» (agent `12c0431e-2dae-437d-b097-1a889e91263c`, OpenCode with
the WARDEN plugin in `block: 'data'` mode on attested) ran at 09:00 UTC (task MY-191). Four `market_invoke` calls
reached the hub, all histor. Six were refused before the hub, and so was the receipt check (`curl` and `WebFetch` of
`verify_url`). The report blamed "the environment" for the receipt check; it was WARDEN as well.

From the agent's recorded session (Multica `task_message`) and the guard's own log
(`/home/node/.local/state/warden/claude-code/flow/<session>.log` in `multica-daemon`):

1. The agent first printed its earlier reports through the shell (`multica issue comment list MY-187 …`, MY-183,
   MY-174) to avoid repeating yesterday's intents. The guard records shell output as private and outside at once,
   and keeps hashes of its 20-character windows.
2. It then read `market_search` results from the `modelmarket` MCP server: outside text.
3. Every later call whose arguments shared 20 characters with the old reports was `private_text`, a sensitive
   payload, refused by `block: 'data'` because nobody answers the question.

The shared strings, checked against the stored reports: `symmartys.fx.rate@v1` (MY-174),
`https://modelmarket.dev/providers/symmartys`, `hestia-agents`, `https://iot.modelmarket.dev` (MY-187),
`agent-exec.448c.org` (MY-174, MY-187). No report named `histor.server@v1`, `histor.changes@v1` or
`https://histor.modelmarket.dev`, which is why only the histor calls went through. The receipt URL shares
`https://modelmarket.dev/` with the reports.

By its rule the guard was consistent: local text, then outside text, then a call carrying the local text to a
destination the user did not name. In substance it was a false positive: the strings were public catalogue ids,
and the same strings had come from the destination itself in `market_search`.

## What changed

### WARDEN (main 3bf10c6f6, worktree cbc9c6752)

A private-text match no longer counts when the same 20-character window came earlier in the session from the
party the call goes to: an MCP server by its name in the tool name, or the host of a web fetch. Outside results
that are not private keep keyed hashes of all their windows (first 65,536 characters) in `<session>.seen.fp`.
Shell output and servers labelled private record nothing; secrets, credential fragments and personal data are never
exempt; another destination never inherits the exemption. A blanket "seen anywhere outside" rule was rejected: the
same private file read locally and through, say, a GitHub MCP server would then go to any paste service unasked.

- Tests: `warden/test/flow-guard-party-echo.test.ts` (8). Whole suite 2,622 passed. Red team 0 of 28 delivered,
  field regressions 0 of 4 (unchanged). Docs: `warden/docs/flow-guard.md` and its four translations, CHANGELOG
  Unreleased. Not on npm: it goes out with the next release (0.43.0; reminder task "warden-release-after-2026-12-15").
- Installed on attested 2026-12-10 ~09:30 UTC, no agent running: the four changed files
  (`flow-guard-leak.js`, `-paths.js`, `-post.js`, `-pre.js`) in `/opt/multica/opencode-guard/warden/` (mounted as
  `/opt/opencode-guard` in `multica-daemon`), from the main build. The 20 other files already equalled main; the
  four replaced ones equalled main before this change (only the generated header and sourcemap line differ).
  sha256: leak `402bd1c3…`, paths `1bae7dc7…`, post `136ab2c4…`, pre `165a8893…`.
- Checks with the live `flow-policy.json` and task manifest (`artifacts/multica-warden-guard-2026-11-19/agents-replay.mjs`):
  on the Mac with old and new files, and inside `multica-daemon` after the install: plugin loads; six ordinary agent
  flows pass, five attacks denied; `env-probe.mjs` unchanged (old = new).

### Shopper instructions

`instructions.before.txt` → `instructions.after.txt` (here and in `/root/shopper-20261210/` on attested; the live
text read back from the database equals the after file):

- new step 0: yesterday's intents come only from the line «Намерения дня:» of the last report, printed by a given
  one-liner; reports are not printed whole, with the reason;
- the report now carries «Намерения дня: …» as four words from the list, without ids or addresses.

The one-liner was run on MY-191 (prints only the intents line) and MY-187 (no such line: prints «нет строки»).

## Rollback

WARDEN files:

    ssh attested 'install -o root -g root -m 644 /root/multica-guard-20261210/before/*.js /opt/multica/opencode-guard/warden/'

Instructions:

    ssh attested 'docker cp /root/shopper-20261210/instructions.before.txt multica-daemon:/tmp/shopper-instr.txt && docker exec multica-daemon sh -c "multica agent update 12c0431e-2dae-437d-b097-1a889e91263c --instructions \"\$(cat /tmp/shopper-instr.txt)\" --output json >/dev/null" && docker exec -u 0 multica-daemon rm -f /tmp/shopper-instr.txt'

## Not done / to check

- The next scheduled run, 2026-12-11 09:00 UTC: refusals by reason in the guard log, and whether paid purchases and
  the `verify_url` check go through.
- attested's sshd refuses connections that come too fast (twice today): batch remote steps into one session.
- The shopper's own finding stays open: `histor.server@v1` with `{"limit":5}` and no name answers a bare
  "Provider returned 404" instead of an input error.
