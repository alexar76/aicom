# Speech is Cheap, second pilot window: 5 January 2027 00:00 UTC to 19 January 2027 00:00 UTC

Ilya's mail of 24 December: 68 tagged unsigned quotes in the first window (9 to 23 December UTC), no paid job, no
paying wallet, 0.00 USD. He proposed the dates above and asked for `X-ModelMarket-Pilot: 1` on real user traffic only.

## Whose the 68 were (our nginx log of the x402 door, by time and User-Agent)

| Caller | Quotes |
|---|---:|
| BotsRated-mcp-probe/0.5, 12 minutes past nearly every hour from 21 December, another party's rating service | 50 |
| FaceabotProbe/1.0 | 11 |
| kitscout-free-test/1 | 3 |
| Toolhub-Crawler/1.0 | 1 |
| mcptry.com indexer | 1 |
| Our own page capture, 17 December 19:43:35 UTC (his question: yes, ours) | 1 |
| No line in our log: 22 December 02:12 UTC, the disk was full (below) | 1 |

The provider's exclusions (two checks on 12 December, four on 16 December) are ours in the log too. No quote we could
match came from a user. Method: quote-sized answers (3,500 to 3,999 bytes) of `POST /tools/mcp/x402`.

His list of minutes, compared on 24 December: 67 of 68 have a quote in our log within a minute, and every quote in our
log inside his range is on his list. The 68th is 22 December 02:12 UTC. From 02:10 to 02:12 nginx wrote no access lines
("No space left on device" in its error log). BotsRated asked at 01:12:43 and 03:12:41, so the minute fits its hourly
round; that is an inference, nothing recorded the caller.

## What changed

`okx-a2mcp`: the header is sent only between the two dates and only when the MCP door says the call may be a user's:
not from our addresses, and from a client that names itself and not as a bot, probe, monitor, indexer or test
(`isUserTraffic` in `src/mcp/server.js`). Robots still get their quote, without the tag. A robot under a browser's or a
library's name cannot be told apart and would still be tagged. The Ni Biashara tag is unchanged: they count settled
calls on a SKU, not quotes. The hub's comment in `external_services.py` still names the first window: next hub release.

## Rollout, 24 December 2026 (owner: «выкатывай шлюз на factory-vps»)

- `okx-a2mcp` on factory-vps: `nb-window-20261224` to `okx-a2mcp:sic-window-20270105` (`fa8c2dea1e3c`), started 17:49:14
  UTC, healthy. Kit `kit-window-20270105`, on the host `/root/sic-window-20270105`.
- Before: 32 of 32 running files as expected, and the 32 target files equal `main` `c7ab13a81`. After: 32 of 32 as in
  `main`. No environment name added or removed.
- The seven MCP doors, `/health` and the x402 index are identical before and after. Both quotes answer from the public
  address (0.01 USD transcription, 0.03 USD carrier check).
- The tag rule was run inside the new container with a set clock and a stub in place of the provider: no tag today and
  on 4 January 23:59:59; tag on 5 January 00:00 and 18 January 23:59:59; none on 19 January 00:00; none for a robot. The
  five robots of the first window are recognised by name.
- Two calls got a 502 from nginx during the switch, at 17:49:47 (doors `security` and `domains`).
- Rollback: the previous container is kept as `okx-a2mcp-security-prev-1798134555064257030`.
