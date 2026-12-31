# Hub 3.29.0 on seven hubs · 30 December 2026 UTC

Owner: «Да, делай» (30 December), to: state the result in the 402 together with its hash signed by the hub, roll it on all hubs.
Release note: `aimarket-hub/docs/release-3.29.0.md`. Code: main `65bb3294e`, five package files:

| File | What changes |
|---|---|
| `x402_output_terms.py` (new) | the signed statement of a listing's output schema, and `verify` |
| `hub_routes/middleware.py` | puts the statement and `accepts[].outputSchema` into the 402's JSON body |
| `hub_routes/payments.py` | remembers which listing a 402 sells; a routing fee or an offer without one payee sells none |
| `mcp_gateway.py` | compact MCP refusals leave the schema out and keep the statement |
| `__init__.py` | version 3.29.0 |

No setting, no migration, no plugin file. `AIMARKET_X402_OUTPUT_TERMS=0` switches it off. Before the release: the whole hub suite,
5,102 passed, 0 failed; then 39 test files on MCP, A2A, x402, payments, receipts and the registry entry again on the final code.

**The home page of modelmarket.dev.** On the same morning another session had put the Probity block into the running container with
`docker cp` (`artifacts/hub-probity-home-2026-12-30`). `apex_pages.sh` checked that the two running files are main's and added them to
the new image, so the block is now part of the image.

Before the roll the open alerts were the known disk warnings only (factory, competing-lab, pingblip).

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| MOMUS's copy (admin-vps), after a rehearsal on a copy of its data with 3.29.0 and back to 3.28.1 | 12:33:23 | `ecosystem-aimarket-hub-1-security-prev-1798634003092528150` |
| hub.modelmarket.dev (competing-lab) | 12:33:29 | `modelmarket-hub-security-prev-1798634009253619452` |
| hunt.modelmarket.dev (competing-lab) | 12:33:55 | `signal-hunt-hub-1-security-prev-1798634035456415216` |
| hub.attestedmemory.net | 12:33:56 | `attested-memory-hub-hub-1-security-prev-1798634036184928191` |
| independentai.network/hub | 12:33:56 | `bash /root/hub-3290-20261230/indep.sh rollback` (venv `hub-3281-20261227`) |
| uni.modelmarket.dev (factory-vps) | 12:33:57 | `modelmarket-hub-uni-security-prev-1798634037044220115` |
| modelmarket.dev, right after the 12:34:19 payout run, only THEMIS in its namespace | 12:34:20 | `modelmarket-hub-security-prev-1798634060046466386` (factory-vps) |

Database copies: `/root/hub-backups/*-pre-3290-20261230T12*`; Independent's roll makes none. Host copy of the kit:
`/root/hub-3290-20261230`, compared with the Mac's by hash on all five hosts.

## After

- The five files equal main in all seven; the containers are healthy, no restarts, no tracebacks.
- `snapshot.py` before and after differs only in the version on all six public hubs.
- `terms_check.mjs`, a stranger's check with Node alone on a real 402: 8 of 8 on modelmarket.dev (`platon.random@v1`) and on
  uni.modelmarket.dev (`geo.distance@v1`). The PAYMENT-REQUIRED header stays 2,480 characters.
- `live_check.mjs` with `EXPECT_DEFAULT=3` on a free call: 16 of 16 on the five public hubs that have one (not uni).
- Over MCP a refusal on modelmarket.dev carries the statement and not the schema (5,541 characters).
- The payout runs of 12:34 and 12:35 finished; THEMIS is healthy in the new namespace; the Probity block is on the page.
- **Hubs with no statement to show yet.** hub.modelmarket.dev and hunt.modelmarket.dev name no wallet, so their 402s have no
  payment nonce. The 402s seen on hub.attestedmemory.net and independentai.network/hub are for the hub's routing fee, which delivers
  nothing. By design none of them states anything.
- **Not checked:** a paid call after the roll. Nothing in the payment or delivery path changed, but nobody has paid since.
