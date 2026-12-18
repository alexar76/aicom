# Apex hub: llms.txt for assistants, the icon, the ACEX addresses · 18 December 2026 UTC

Owner, 18 December: «Выкладка хаба», then «выкатывай адреса ACEX тоже». Live on `modelmarket-hub` (factory-vps) since 10:45:58 UTC, image `hub-llms-icon-20261218:modelmarket-hub`, built FROM the running `portal-e13398a4c:modelmarket-hub` with five files from main.

## What changed

| File in the image | From main | Why |
|---|---|---|
| `aimarket_hub/static/llms.txt` | bc7076245 | Names the paid x402 door (`/tools/mcp/x402`, `transcribe_audio`) and the everyday tools (`/services`, its sitemap). ChatGPT and Claude fetch the site on their users' behalf; the file said nothing of either. |
| `/app/terminal-home.html` and its copy in `static/ui/` | 26cff878d | The home page declares `/favicon.svg` and `/favicon.ico`. The copy in `static/ui/` was a release behind the served one; both now equal main. |
| `aimarket_hub/deployments/base-mainnet.json` | 5058052ad | The Agent Capital Exchange set redeployed on Base on 14 December. The hub had resolved the five superseded contracts for four days. |
| `aimarket_hub/hub_routes/pages.py` | 9fd8d50ff | Another session's text change of 17 December (the studio's source is in alexar76/hephaestus), in main and not running; rolled so the hub equals main. |

Before the roll every other package file of the running hub equalled main (215 files), so after it the hub runs main.

## ACEX before switching

Read on Base at block 71,998,622 (18 December): the five superseded contracts hold 0 USDC and 0 ETH, the old `AgentAuditPool` is paused, and the five new contracts have code and hold nothing, as the on-chain journal says (`docs/onchain-journal.md` §10). The running hub had no address override in its environment. After the roll the hub resolves the new set (checked in the container). No money moved and no transaction was sent.

`/ai-market/v2/capital/listings` and `/audit` answer 503 "the Agent Capital Exchange listings ledger is not available on this hub", before and after the roll (the access log has the same 503 on 17 December). Not changed here.

## Checks

- Full hub suite on the worktree: 4,604 passed, 56 skipped, 3 deselected.
- Kit `/root/hub-llms-icon-20261218`: the five running files equalled the expected hashes before the build and before the roll; the new image carries the expected hashes; a smoke inside it read the new llms.txt lines, the icon line and the new ACEX addresses.
- The roll waited for the publisher payout run (finished 10:45:50 UTC), checked that only `themis` shares the hub's network namespace, backed up the database (`/root/hub-backups/modelmarket-hub-pre-llms-icon-20261218-20261218T104550Z.db`, 7.9 MB), and swapped with `rollout_container.py` against both health URLs. The next payout run succeeded.
- From outside after the roll: `/llms.txt` equals main and names the door and the sitemap; the home page declares the icon; `/`, `/mcp`, `/ai-market/v2/health`, `/start`, `/developers`, `/tools/`, `/services` and `/.well-known/ai-market.json` answer 200; MCP `tools/list` returns 13 tools, as before. Errors in the log since the roll: the routine fetches of two outside services that are not hubs.

## Rollback

Containers `modelmarket-hub-security-prev-1797590751842022582` and `themis-security-prev-1797590751842022582` (stopped), snapshot `/root/security-rollbacks/modelmarket-hub-1797590751842022582`. Roll back with the same `rollout_container.py` onto the previous image `sha256:aaf9b605…`, right after a payout run, and check the hashes in `old.sha`.

## The other five hubs, 10:57–11:02 UTC

Owner: «Выкатывай». Each of the five ran llms.txt, `pages.py` and `base-mainnet.json` exactly as the apex did before (checked file by file against the hashes this change was made from), so the same three files went onto each, FROM the image or venv it ran. The home page did not: those hubs run older or their own home pages (Attested its own design), and `/favicon.svg` exists only on modelmarket.dev, so the icon line would point at nothing there.

Kit on each host: `/root/hub-llms-acex-20261218` (`hub/expect.txt`, `hub/smoke.py`, `build.sh` and `roll_hub.sh` from the 14 December kit, `after.sh`; on Independent `indep_llms_acex.sh`). The smoke passed on every new image and venv and failed on every running one. Every switch backed up the database and could restore the previous container if health did not answer.

| Hub | Host, unit | Switched (UTC) | New | Rollback | Database copy |
|---|---|---|---|---|---|
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 10:57:44 | `hub-llms-acex-20261218:modelmarket-hub-uni` | container `modelmarket-hub-uni-security-prev-1797591467045706364`, image `4f37450d…` | `/root/hub-backups/modelmarket-hub-uni-pre-llms-acex-20261218T105744Z.db` |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 10:58:36 | `hub-llms-acex-20261218:signal-hunt-hub-1` | container `signal-hunt-hub-1-security-prev-1797591517714783845`, image `d60fc2ed…` | `/root/hub-backups/signal-hunt-hub-1-pre-llms-acex-20261218T105836Z.dump` |
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | 10:59:38 | `hub-llms-acex-20261218:modelmarket-hub` | container `modelmarket-hub-security-prev-1797591578851124108`, image `749f3ce6…` | `/root/hub-backups/modelmarket-hub-pre-llms-acex-20261218T105938Z.db` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | 11:00:43 | `hub-llms-acex-20261218:attested-memory-hub-hub-1` | container `attested-memory-hub-hub-1-security-prev-1797591644825641953`, image `8aa373af…` | `/root/hub-backups/attested-memory-hub-hub-1-pre-llms-acex-20261218T110043Z.dump` |
| hub.independentai.network | indep `independentai-hub.service` | 11:01:45 | venv `/opt/independentai/venvs/hub-llms-acex-20261218`, drop-in `zzzzzzzzzzz-hub-llms-acex-20261218.conf` | `./indep_llms_acex.sh rollback` (back to venv `hub-3230-bindpay-20261214`) | none (no migration) |

After each switch: healthy, 0 restarts, no traceback, health reports 3.23.0, the three files are the new ones. From outside, all six hubs answer health `ok` 3.23.0, and five serve the new llms.txt. `hunt.modelmarket.dev/llms.txt` answers 404 at nginx: that site sends only its own paths to the hub. The hub behind it serves the new file.

Rollback for a container hub: `bash roll_hub.sh <container> <previous image> <health URL> [postgres container]` in the kit, with the image of the table above.

## Not done

- The home page of uni, hunt and the canary is older than main, and `landing.py` (and on four of them `tutu_esim.py`) differs from main: the 16 and 17 December rollouts of another session went to the apex only. Attested and Independent keep their own home pages by design. Not changed here.
- The price line and the data page for the home page: their texts wait for the owner.
