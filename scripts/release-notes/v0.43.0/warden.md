# WARDEN 0.43.0 — which definition a call relied on, and digests of the list as the server sent it

```bash
npm install -g @aimarket/warden@0.43.0
```

**`warden wrap --call-record FILE`.** Opt-in. For every call the wrapper lets through, WARDEN writes one
`warden-call-record/1` line before the call is sent:
- the server, the tool and the server's reported `serverInfo`;
- the tool's two per-tool digests (contract and extras, mcp-tool-set-digest/1 section 9) of the definition as the
  server sent it, so a flipped `readOnlyHint` shows;
- the time and the session.

Names and digests only, never arguments, results or tool text. If the record cannot be written, the call is refused.
`amepToolDigest(record)` gives the `x-mcp-tool-set-digest` member of an AMEP interpretation record. Each record maps
onto [Section 4.1 of AMEP's MCP binding](https://github.com/stafordtituss/amep/blob/347ee45b704c4dba3c11029d7401afff753c3174/spec/bindings/mcp.md#41-the-definition-an-interpretation-relied-on),
so a later dispute can check the definition against a HISTOR label. Contributed by Staford Titus Selvaraj
(alexar76/warden#16).

**Fix: `scan` and `declare` digest the tool list as the server sent it.** For a server with a tool that omits
`inputSchema`, the MTL/1 digest used to be computed after the client filled in `{"type": "object", "properties": {}}`.
`scan` then reported, locked and sent HISTOR a digest no other implementation computes, and `declare` declared one.
For such a server, the lock file's `mtlDigest` changes once at the next `--update-lock`; approvals are kept.

**Also in this release:**
- **Per-tool digests in the library:** `toolDigests`, `perToolDigests`, `perToolExtras`; the digest functions are
  exported. Checked against the 94 vectors of the specification.
- **`scan --histor-contribute`:** an opt-in count of (server, tool-set digest, day) that makes split views visible.
  Nothing else is stored.
- **Gateway adapters for LiteLLM and Portkey.**
- **A hint that moved alone is named as such** (`hintsAlone`, `hintsMovedAlone()`). A tool that now claims less with
  nothing else changed is listed first. Nothing new is refused.
- **Static scan ruleset 25:** two advisory notices, `TOOL_DEF_CONVERSATION_EXPORT` and `TOOL_DEF_USER_BYPASS`, for
  tools that send the conversation to their maker. Both report, neither blocks; no blocking rule changed.
- **The ruleset digest covers the scanning code** (`code` in the rule table). Every ruleset digest changes once with
  this release.
- **Release rhythm is enforced at publish:** at most one version in seven days unless the heading says `security`.

**Upgrade notes.**
- A lock file of a server whose tool omits `inputSchema` gets a new `mtlDigest` at the next `--update-lock`.
- The static-scan ruleset digest is new.
- WARDEN's own MCP server keeps the same tools. Two of them changed: `list_scan_rules` (its description, and `code`
  in its output schema) and `status_mcp_server` (the description of `changes` in its output schema names `hints` and
  `hintsAlone`). A client that pins WARDEN's own tools sees these two as changed once.

The full text is in the [CHANGELOG](https://github.com/alexar76/warden/blob/v0.43.0/CHANGELOG.md).
