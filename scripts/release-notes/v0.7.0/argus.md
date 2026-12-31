# ARGUS 0.7.0 — private by default, models chosen on a market, WARDEN 0.43.5

Since 0.6.3 (2026-12-08).

```bash
npm install -g @alexar76/argus3@0.7.0
```

**Changed behaviour: private by default**

- A task is `private` unless the config says `market.sensitivity: "public"`. Owner memory, chat history and the output
  of any tool that is not a public read keep it private. In a private task every call that leaves the machine asks for
  an exact approval that shows the arguments.
- A private step falls back only to a local model or to a market that enforces ownership, never to a separate remote
  API. A `secret` task runs on a local model only and calls no network tool.
- Requests over the hosted HTTP channel or the stdio MCP server run isolated: no owner memory, no history, public read
  tools only.

**WARDEN 0.43.5** (was 0.43.0). The static scan ruleset stays 25. A pin approved before `toolsHashVersion: 2` is no
longer reported as `TOOL_DEF_DRIFT` when the server only lists a member the old pin never covered, and private text
that a destination itself sent may go back to it.

**Added** (each is off until it is configured)

- A provider of kind `market` reads the offers of a DYNAMIS server and chooses a model for each step. An offer must fit
  the step and the budget; private data goes only to the providers you name as your own. Using the market needs the
  exact approval `dynamis.market.use`.
- A tier may name a `fallback` model on another provider and one `localFallback` model; a provider may set `timeoutMs`
  (1000–900000, default 120000).
- `economy.prepaid`: a dedicated prepaid account for small ModelMarket purchases, with limits per call, per top-up and
  per day.
- `/warden_review <server-id>` in the owner's private Telegram chat shows what changed in an MCP server's tool
  definitions and lets the owner approve the new set.
- A question about the current date or time is answered from the host clock.

**Dependencies.** The lock file pins `htmlparser2` 12.0.0 and with it `domutils` 4.1.2 (two denial-of-service advisories
against `domutils` up to 4.0.2, reached through `mailparser`). ARGUS's mail path does not call the affected functions,
and the text read from HTML messages is unchanged.

Full list: [CHANGELOG.md](https://github.com/alexar76/argus/blob/main/CHANGELOG.md).
