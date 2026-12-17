# WARDEN 0.43.5 — agent skills in `scan`

```bash
npx -y @aimarket/warden@0.43.5 scan
```

**`scan` reads agent skills and keeps them in the same lock as the servers.** A skill is a folder with a `SKILL.md`
and the files it points at; it can change after someone read it once.
- Read in the project: `.claude/skills`, `.agents/skills`, `.cursor/skills`, `.codex/skills`, `.github/skills`. When
  the whole machine is scanned, the same folders of the user are read too.
- Every file is hashed; links inside a skill are recorded by their target and not followed. `--update-lock` writes a
  `skills` section into `warden.lock.json`.
- With `--lock`, a skill the lock does not know (`SKILL_LOCK_MISSING`), a skill with a changed, added or removed file
  (`SKILL_DRIFT`) and a skill that could not be read (`SKILL_UNREADABLE`) are blocked: in the table, Markdown, SARIF
  and the exit code. A lock without a `skills` section keeps passing, and the scan says how many skills were not
  compared.
- `--skills DIR` adds a folder, `--no-skills` turns the reading off. The GitHub Action reads skills too and names
  blocked skills in its error line.

**What WARDEN does not claim.** It gives no verdict on what a skill says: it prints notes that never block. Measured
on 16 December 2026: a note on 99 of 124 malicious skills from the registry campaigns of February 2026, on 6 of that
set's 223 benign skills, on none of 105 `SKILL.md` files from seven widely used repositories, and on 7 of the 687
poisoned skills of SkillHarm, which are written to read like ordinary instructions. Method and counts:
`docs/evidence/skill-notes-2026-12-16`.

**Fixes.**
- `scan --project` in a project with no MCP config file read every client file of the user and started those
  servers. It now reads nothing.
- A pin approved before `toolsHashVersion: 2` was reported as `TOOL_DEF_DRIFT` when the server listed a member the old
  pin never covered. It is now reported as the format upgrade alone; the call is blocked in both cases, as before.

**Open WebUI.** Clients can request checked document editing with `features.warden_document_edit`.

**Since the previous GitHub release (v0.42.0)** npm also got 0.43.0 to 0.43.4: `wrap --call-record`, digests of the
tool list as the server sent it, static scan ruleset 25 (two advisory notices about tools that send the conversation
to their maker), `scan --histor` in the README, and Open WebUI and Open Terminal fixes. Details: `CHANGELOG.md`.

No rule that blocks changed in 0.43.5; the static scan ruleset stays 25.
