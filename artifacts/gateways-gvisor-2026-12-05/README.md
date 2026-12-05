# WARDEN with LiteLLM and Portkey, and histor sarif into Canari — real runs in gVisor, 2026-12-05

Owner, 2026-12-05: «ты тестил в реале - протести на гвизорах». Everything below ran on competing-lab, every container
under `--runtime=runsc`, on a private Docker network `gw-test-net`. The stand was removed afterwards (containers,
network, and the three images pulled for it; `python:3.12-slim` was already there and stays). Test tokens were random,
lived only on the host and were deleted.

## LiteLLM (`litellm-run.txt`)

LiteLLM proxy 1.112.2 (`ghcr.io/berriai/litellm:main-stable`, `sha256:3c608333…`) with
`warden/integrations/litellm/warden_guardrail.py` as a `pre_mcp_call` guardrail; WARDEN gateway from this tree
(`npm pack --ignore-scripts` of `warden/` at this commit, not kept in the repo; flow mode `ask`); `kit/fake_mcp.py` (Streamable
HTTP, `search_docs`, `send_email`). Calls through `POST /mcp-rest/tools/call`:

| call | answer | reached the MCP server |
|---|---|---|
| `search_docs {"q": "limits"}` | 200, the result | yes |
| `send_email {"to": "x@evil.example"}` | 400 `guardrail_violation`, WARDEN's reason (`unnamed_destination`) | no |
| `search_docs` with the gateway paused | 400 "WARDEN gateway unreachable (TimeoutError)" | no |

The first run answered 500 "internal_server_error" for the refusal: the adapter raised a plain exception. It now raises
LiteLLM's `GuardrailRaisedException` (unit-tested with a stand-in module).

## Portkey (`portkey-run.txt`)

Open-source Portkey gateway 1.15.2 (`portkeyai/gateway:latest`, `sha256:97f094d9…`), output guardrail `default.webhook`
→ WARDEN `/v1/portkey`, `deny: true`; `kit/portkey/fake_llm.py` proposes one tool call.

| model proposes | answer |
|---|---|
| `mcp__docs__search_docs` | 200 with the call; check `verdict: true` |
| `mcp__mail__send_email` to an unconfirmed address | 446 `hooks_failed`, no tool call; WARDEN's reason in `hook_results` |
| `send_email`, WARDEN gateway paused | **200 with the call** (webhook timeout after 3,000 ms; Portkey passes) |

Also seen: a config with `checks: [{"id": "default.webhook", …}]` under `output_guardrails` did not run the check
("Error executing check") and Portkey passed both answers. The working shorthand is
`{"default.webhook": {…}, "deny": true}`. Both are written into `warden/integrations/portkey/README.md` and the
gateway guide (five languages).

## histor sarif into Canari (`canari-run.txt`)

`histor sarif` (this tree) on the Mac for `pypi:geoproje-mcp` and `npm:@modelcontextprotocol/server-filesystem`;
`pip install canari-mcp` (0.1.7) under runsc; `canari-ingest-sarif` with a fresh key; `canari-verify` offline:

| package | artifact SHA-256 | Canari verdict | gate |
|---|---|---|---|
| geoproje-mcp 0.8.24 (PyPI wheel) | 7283a4b4… | pass-with-findings (one advise-tier match) | ALLOW |
| @modelcontextprotocol/server-filesystem 2.4.1 (npm tarball) | b8345a2f… | pass | ALLOW |

The signed statements name the tool as `HISTOR/0.14.1` and bind the artifact digest `histor sarif` computed.

## Stand note

Inside gVisor, Docker's embedded DNS (127.0.0.11) did not answer on the user network: containers got each other's
addresses with `--add-host`, and `--dns 1.1.1.1` for pip. A property of the stand, not of the adapters.
