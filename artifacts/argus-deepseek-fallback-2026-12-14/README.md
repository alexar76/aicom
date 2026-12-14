# ARGUS on attested: DeepSeek takes the steps DYNAMIS cannot (2026-12-14)

The owner asked: «настрой чтобы при отключении автоматом переключался на дипсик».

## Why it was needed now

The owner asked whether ARGUS was running on Qwen3.5-9B. At 12:55 UTC `argus ask "Сколько будет 17*23?"`, run in the
`argus` container, failed. Both DYNAMIS providers (Mac `pe28fa…`, Windows `pe8e60…`) advertise `qwen3.5-9b` with
`"tools": false`, so the market had no offer for a tool-use step: "no offer can take this tool-use step … no function
calling". Only the triage step ran, on the Windows 9B. The tools flag was passed to the DYNAMIS session; it is not
fixed here.

## What changed

- Code: main 167297208, `models.<tier>.fallback = { ref, pricing }`. See `argus/docs/market-model-selection.md`.
- Running image: `argus-private:deepseek-fallback-1672972`, an overlay FROM `argus-private:pack-credit-994f5047d`:
  - `providers/router.js` and the new `providers/model-fallback.js`, both built from main;
  - the running `core/agent.js` with one line changed, so the meter counts the step at the fallback's price.
- Before the roll:
  - the running `router.js` equalled main's build, and `previous.sha` held both replaced files' hashes;
  - no checkout was in progress, and the log showed no activity for 10 minutes.
- `/root/argus/argus.config.json`:
  - added the provider `deepseek` (`https://api.deepseek.com/v1`, `DEEPSEEK_API_KEY`, already in the container's env);
  - added `fallback: deepseek/deepseek-flash` on triage, core and heavy, priced at `deepseek-flash` peak rates read
    from api-docs.deepseek.com that day: 0.3 in, 0.006 cached, 1.2 out per 1M tokens (off-peak is half);
  - the previous file is kept beside it as `argus.config.json.before-deepseek-fallback-<stamp>` and in the release
    folder.
- Rolled at 13:02:55 UTC with `roll.sh` (in this folder; the kit is `/root/argus/releases/deepseek-fallback-1672972/`).
  Health and MCP were OK and the router lists `deepseek`. Restarts 0.

## Checked after

The same `argus ask` printed `391`:

- the router logged "dynamis-trusted could not take this step (market: no offer can take this tool-use step …); using
  deepseek/deepseek-flash";
- the meter recorded 17,839 tokens in and 38 out, costing $0.0054.

Triage steps that DYNAMIS can take still go to the GPUs.

## Left out, as in the earlier ARGUS overlays

The running image is a 0.6.2 overlay, and these main changes are still not in it:

- `core/agent.js` beyond the meter line: prompt sanitisation, external DYNAMIS consent, resolved-model pricing;
- `core/approval-preview.js`, `cli/util.js`, `cli/commands/doctor.js`, `setup/wizard.js`;
- `ecosystem/knowledge.js` and `deployments.base.json`.

They wait for a coordinated ARGUS release (release `43187afbb` already recorded this). The summary line
"answered locally — no external trust dependencies" in the old `agent.js` does not mention a fallback model.

## Way back

On attested, in `/root/argus`:

```
cp -p releases/deepseek-fallback-1672972/docker-compose.previous.yml docker-compose.roster.yml
cp -p releases/deepseek-fallback-1672972/argus.config.previous.json argus.config.json
docker compose -f docker-compose.yml -f docker-compose.roster.yml up -d --force-recreate --no-deps --no-build argus
```
