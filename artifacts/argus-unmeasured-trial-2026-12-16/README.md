# ARGUS on attested: first try of an offer whose speed is only guessed (2026-12-16)

The owner answered «Да, исправь» to the question whether ARGUS should try an unmeasured provider once rather than
refuse it on a guess.

## Why

ARGUS guessed prompt time from the model's size when it had no measurement. For a 17,065-token tool step, the guess was
250–290 s on the owner's two DYNAMIS GPUs, over the 240 s deadline, so ARGUS refused both and sent every tool step to
DeepSeek. It never tried them, so it never measured them. On 2026-12-15, one forced run with a 6-minute limit showed
the RTX 4060 laptop answers that step in 15 s, and the normal config picked it from then on.

## Change

Code: main 670f7f84d (`argus/src/providers/market-selector.ts`, `market.ts`, tests, docs, changelog).

- When no offer qualifies, the unmeasured offer with the fastest guess gets one try with the whole deadline. An offer
  is unmeasured when the ledger has no finished call of 1000+ prompt tokens for it and the provider reports no prefill
  speed.
- Offers that fit always come first. A step makes at most one such try, so the worst case is one deadline before the
  tier's `fallback`.
- After a failed try, that provider and model are not tried this way again for six hours.
- The log line ends with "first try: its speed was only guessed".

Tests: 674 passed, 10 skipped. `tsc` reports one error in `src/mcp/pin-review.ts` (`policy.approvers`). That error was
already in main and is not part of this change.

## Rollout

- Kit on attested: `/root/argus/releases/unmeasured-trial-670f7f8/`, with the files beside this README plus the payload.
- Image: `argus-private:unmeasured-trial-670f7f8`. It overlays `argus-private:deepseek-fallback-1672972` with
  `providers/market.js` and `providers/market-selector.js` built from main. The config is unchanged.
- Before the roll, the running copies of both files differed from main only by this change (diffed file by file), and
  `model-outcomes.js` was equal. The image's older 0.6.2 core files stay left out, as in the DeepSeek fallback record.
- Rolled 2026-12-16 05:38:32Z, restarts 0. `/health` reported model `dynamis-trusted/auto` and MCP 1/0/0.

## Live check (05:38–05:40Z)

Only the Mac was online; Windows was not connected. `argus ask` with the normal config:

`market: qwen3.5-9b on dynamis-e28fa3e443836338ff4b (first try: its speed was only guessed), score 0.00, ok`

The answer was correct, with 17,065 prompt tokens in 121.8 s. Before this change, ARGUS would have sent the step to
DeepSeek. The Mac now has a measured speed in the ledger, so later steps judge it on that.

## Way back

```
cd /root/argus
cp -p releases/unmeasured-trial-670f7f8/docker-compose.previous.yml docker-compose.roster.yml
docker compose -f docker-compose.yml -f docker-compose.roster.yml up -d --force-recreate --no-deps --no-build argus
```
