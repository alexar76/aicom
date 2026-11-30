# WARDEN 0.41.0 — who approved a tool set, and the sets a publisher declares

```bash
npm install -g @aimarket/warden@0.41.0
```

**Signed approvals.** Before this release, a pin recorded which tool definitions were approved and when, but not by
whom. Anyone who could write the state file could write `approvalMode: "operator"`. Now an approver can sign:

- `warden-mcp approver keygen --as NAME --out FILE` creates an Ed25519 key with mode 600.
- `pins approve --approver-key FILE --as NAME` signs the approval. The signature covers the definitions hash, the
  launch identity, the server id, the decision and the time.
- `wrap --approvers FILE` and `scan --approvers FILE` admit only approvals signed by a key in that list, under the name
  the list gives it. Anything else is refused with `TOOL_DEF_APPROVER_UNVERIFIED`.
- `scan --update-lock --approver-key FILE --as NAME` signs lock entries.
- The verdict log names the approval each verdict rested on.
- The MCP tool `approve_mcp_server` never signs.

**Declared tool sets.** A publisher can name the tool sets its server serves by MTL/1 digest, with `histor declare`.
- `wrap --histor-declared NAME` refuses a privileged call unless the digest of the list the server sent is one HISTOR
  reports for exactly that name. HISTOR must report it from the registry entry, the file the entry points at, or a
  statement signed with the registry key.
- WARDEN compares the digests itself, but it trusts HISTOR for the list and where the list came from.
- `scan --histor` reports `HISTOR_UNDECLARED_TOOLSET`.

**Fixes from a review of this release:**
- **A broken flow policy now refuses guarded calls.** A `flow-policy.json` that cannot be read, is not a JSON object,
  or names an unknown mode used to fall back to the defaults. The refusal states the reason.
- **`scan --update-lock` keeps the lock unchanged, and exits 1, when a config cannot be read.**
- **A pin check that throws blocks at every threshold under `pinToolDefs` or `requireApproval`.**
- **`--histor-revision` digests the tool list as the server sent it.**
- **HISTOR verdicts in `wrap` expire.** An answer is kept for 60 seconds; a HISTOR error is retried after 5 seconds.

**Upgrade note.** A path set in `WARDEN_FLOW_POLICY` must now exist. If it does not, guarded calls are refused until
the file is written (`{}` gives the defaults) or the variable is removed.

The static scan ruleset (v24) and the malware list are those of 0.40.0. WARDEN's own MCP server keeps the same nine
tools. Two of them changed: `approve_mcp_server` (its description) and `status_mcp_server` (its output schema).

The full text is in the [CHANGELOG](https://github.com/alexar76/warden/blob/v0.41.0/CHANGELOG.md).
