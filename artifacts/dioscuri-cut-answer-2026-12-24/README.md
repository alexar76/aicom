# DIOSCURI: a model answer cut at max_tokens is asked for again · live since 24 December 2026, 21:00 UTC

Owner, 24 December: «Да, разберись» about the posts DIOSCURI skips. Code: aicom main `ff80ed14f`.
Switched on the owner's «Да, переключи»: 20:58:09-21:00:46 UTC (`switch.log`).

## What was wrong

Between 5 and 24 December the scheduler skipped 20 posts (52 slots were scheduled in that time):

| Post kind | Error in the log | Count |
|---|---|---|
| spotlight | `malformed openai-compatible response` | 9 |
| canon | `malformed openai-compatible response` | 5 |
| poll | `malformed openai-compatible response` | 1 |
| poll | `Unterminated string in JSON` | 4 |
| banter | `Unterminated string in JSON` | 1 |

The model is `qwen/qwen4-max` behind OpenRouter. It thinks before it answers, and the thinking counts against
`max_tokens`. Calls made from the bot's container on 24 December with the spotlight budget of 500:

| Call | `finish_reason` | Thinking tokens | Answer |
|---|---|---|---|
| spotlight, 500 | `length` | 500 | `content: null` |
| spotlight, 500 (second prompt) | `length` | 500 | `content: null` |
| poll in JSON mode, 300 | `stop` | 114 | 422 characters |
| spotlight, 4000 (three calls) | `stop` | 184, 458, 535 | 1,551-1,743 characters, 549-901 tokens in all, 10-16 s |

So the same request fits or not by how long the model thinks that time. An empty answer was reported as
"malformed"; a JSON answer cut mid-string failed in the parser; a prose post cut mid-sentence was posted as it was.
The blank lines in front of the JSON body in the log are the router's padding of a slow answer and were not the
fault: `JSON.parse` accepts them.

## The change

`dioscuri/src/core/llm.ts`: when the provider says the answer stopped at `max_tokens` (`finish_reason: "length"`,
or `stop_reason: "max_tokens"` for Anthropic), the client asks once more with four times the budget, at most 4096,
and twice the deadline. It is the same `chat()`: one unit of the daily budget, and the three attempts for network
errors stay whole. If the wider answer is still cut, text that exists is returned; an empty one raises
"answer cut at max_tokens=N before any text". The excerpt of a malformed body now starts at its first non-blank
character.

Tests: 9 new in `test/llm.test.ts`, 8 of them fail on the client before the change; whole suite 402 passed,
`tsc --noEmit` clean.

## What the roll carries

Main was compiled with and without the change and compared with the 65 `.js` files of the running container:

| File | Running container | Why it goes in |
|---|---|---|
| `dist/core/llm.js` | equals main before the change | the change |
| `dist/adapters/telegram.js` | behind main | guard for a bot without a username (Dependabot bumps, `e38a2ab54`); same behaviour while the bot has one |

The other 63 files are equal. The image `aicom-security:dioscuri-cut-answer-20261224`
(`sha256:917308ad…`; the build of 20:55 UTC used for the checks below was `2ebbb5f7…`, the same two files) is the running `dioscuri-ws-20261205` (`c907f0ee`) plus these two files, so the patched `ws`
of 5 December stays. No setting changes; the image generator stays off
(`artifacts/dioscuri-image-sidecar-off-2026-12-24`).

The compose pin on the host is stale: it names `dioscuri-numbers-20261203`, because the roll of 5 December replaced
the container without the file. `switch.sh` writes the new tag into it; `rollback` writes `dioscuri-ws-20261205`,
the image that really ran.

## Checked before the switch

- `switch.sh build` on admin-vps, 20:55 UTC: `smoke.mjs` passes in the new image and fails in the running one
  (no network; a cut empty answer, then a whole one; the client must send `max_tokens` 500, then 2000).
- `live-check.mjs` in the new image against the real provider, three spotlight calls with the budget of 500:
  three whole posts of 1,586-1,674 characters in 8.3, 16.4 and 30.5 s. Two were asked for again
  (one had come back empty, one cut with text), one fitted at once.

## After the switch

- 21:00:26 UTC healthy on `917308ad`; Telegram and Discord adapters up; the blog relay, the numbers relay, the MOMUS
  bulletin and the screenshot provider armed; the image generator not armed; no error line. The only warnings are
  the two `discord guide screenshot rejected` for `magic-ai-factory.com/pulse/`, as on every start.
- The 65 `.js` files of the container equal compiled main `ff80ed14f`. `ws` is still 8.23.0. Memory limit, read-only
  root, the two mounts and the network address are as before. The compose file names the running image again.
- The bot was away from 20:58:09 to about 21:00:20 UTC.

To check on 25 December after the afternoon posts: lines `llm answer cut at max_tokens, asking again with a larger
budget` in `docker logs dioscuri` (each is a post that would have been skipped or cut), and no
`theoxenia slot failed` with `malformed` or `Unterminated string`.

## To switch

`/root/dioscuri-cut-answer-20261224/switch.sh` on admin-vps. The bot is away for about two minutes (it takes the
Discord guide screenshots before its health endpoint opens). The script checks: healthy, the new image, both
adapters up, the relays and the screenshot provider armed, the image generator not armed, no error line; otherwise
it rolls back by itself. Posts are scheduled in the afternoon UTC, so any other hour is free.

Rollback: `/root/dioscuri-cut-answer-20261224/switch.sh rollback`.

## Not covered

- A post that needs more than 4096 tokens with thinking is still cut. None of the measured ones came near.
- Q&A answers (budget 1024) take the same path: a cut answer costs a second call, up to 60 s in all.
- Turning the thinking off (`reasoning: {"enabled": false}` gave a whole post in 6.5 s with 329 tokens) would be
  cheaper, but the field is OpenRouter's own and the client speaks to any chat-completions provider; not done.
