# ARGUS on attested: DeepSeek is the main model, 26 December 2026

The owner: «дипсик верни как основной». Configuration only; the image stays `argus-private:toxic-flow-6b51c1728`.

## Why

At 10:22 UTC ARGUS refused an eSIM price request: `market: no offer can take this tool-use step`. Of the owner's GPUs only the Mac
was online, and ARGUS expected 406 s from it against a limit of 240 s. DeepSeek, the fallback since 14 December, was not tried: since
21 December a private step does not fall back to a separate remote API.

The 406 s is too high. ARGUS had one long call on that Mac to judge by, with 12 output tokens; it derived 0.21 s per output token
from it and multiplied by a third of the 4,096-token allowance. That call took 122 s. The estimate is not changed here.

## Change in `/root/argus/argus.config.json`

- `models.triage`, `core`, `heavy`: `deepseek/deepseek-flash` first, `dynamis-trusted/auto` (the owner's GPUs) as the fallback.
- Provider `dynamis-trusted`: `timeoutMs` 240000 to 480000.

What it means: ordinary messages, history and tool results go to DeepSeek's API and are paid for. A step marked secret still runs only
on a local model. The guard of 21 December is unchanged.

## Check

`/health` names `deepseek/deepseek-flash`. The same request through `argus ask` answered in 7 s, $0.0051; the tool call was declined
because nobody was there to approve it. DeepSeek's account held $6.10.

After the restart WARDEN blocks the `aimarket-web` tools: their definitions changed since they were approved. The owner reviews them in
Telegram with `/warden_review aimarket-web`. The eSIM tools are built in and are not affected.

## Way back

In `/root/argus`: `cat argus.config.json.before-timeout-20261226 > argus.config.json && docker restart argus`.
