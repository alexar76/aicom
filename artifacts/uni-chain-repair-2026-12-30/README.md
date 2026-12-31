# The UNI bubble chain was down for ten hours on 30 December 2026

The alert "An outside buyer can no longer buy end to end" was about the test network (`uni.modelmarket.dev`), not about
payments on Base. Other payment probes stayed green.

## What happened

- 10:33:21 UTC: factory-vps ran out of memory and the kernel killed `anvil` in the container `anvil-uni` (1.2 GB resident;
  the host has 7.9 GB and no swap).
- The process was writing its state file at that moment (`--state-interval 60`, written in place). The file
  `/var/lib/aicom/anvil/anvil-uni-hc-20261031/anvil-state.json` stopped at byte 116,174,902, in the middle of a string.
- anvil refused the file on every start (`failed to parse json file ... EOF while parsing a string`). Docker restarted the
  container 577 times.
- The buyer-journey check (`uni-journey.timer`, every six hours) failed at 12:41 and 18:42 UTC with
  `journey_completed: RPC kept failing`. The alerter reported it from 12:43 UTC.

## Why it was not caught earlier or healed

The protections of October (a last-good copy, quarantine of an unreadable file, a watchdog) were built for the other
test chain, the one inside the monitor. This container had none of them: no memory limit, no good copy since
1 November, and `--preserve-historical-states`, which made both the file (10 MB to 116 MB in two months) and the
process grow with every block.

## Repair, 20:19 UTC

Only the optional member `historical_states` was cut. Everything before it was complete: `block`, `accounts`
(25 accounts, 3 with code, the escrow with 3,574 storage slots), `best_block_number` 2960, 2,970 blocks and
2,039 transactions.

1. `salvage.py` reads the complete members and writes them without `historical_states` (14,090,898 bytes,
   SHA-256 `2c539e65…bc24d0`; the truncated file is `43eb3331…768b`).
2. The result was loaded in a separate container from the same image (700 MB cap, loopback port): chain id 31337,
   block 2960, code at the token and the escrow, the journey wallet's balance 6.45, the receipt and logs of the
   morning's settlement present.
3. `docker stop anvil-uni`, the truncated file moved to the kit, the repaired file installed with the same owner and
   mode, `docker start anvil-uni`. No contract was redeployed and no address changed.
4. `systemctl start uni-journey.service`: all checks ok, `VERDICT: ok` (channel opened, paid call, 0.01 debited on
   chain, 0.99 refunded).
5. `docker update --memory 1g --memory-swap 1g anvil-uni`: the process uses 71 MB now. The cap protects the host;
   it does not protect the file.

On the host: `/root/uni-chain-repair-20261230/` holds the truncated file, the repaired file (a good copy as of block
2960) and the container's settings before the change. Undo of the cap: `docker update --memory 0 --memory-swap -1 anvil-uni`.

## The guard, live since 20:42 UTC

`scripts/ops/uni-chain-guard/` (script, two units, installer; tests in `tests/test_uni_chain_guard.py`, 43 pass).
On factory-vps: `/usr/local/sbin/aicom-uni-chain-guard`, `aicom-uni-chain-guard.timer` every two minutes, copies and
`status.json` in `/var/lib/aicom/anvil/anvil-uni-keep/`, kit in `/root/uni-chain-guard-20261230/`.

- While the chain answers it keeps the state, without the history member, as `last-good.json` (and the copy before it).
- When the chain is down and the container keeps restarting on a file that still has its history member, it writes
  the file back without that member and starts the container. This is the failure of 30 December.
- When the file is unreadable before that point, or missing, it moves it aside and restores the good copy.
- When the file passes 48 MB it stops the container, writes the file back without the history and starts it, so
  neither the file nor the process grows the way they did from 1 November to 30 December.
- A container that somebody stopped (clean exit, readable file) is left alone.

Proved on the live test chain by breaking it twice:

| Break | Done by | Result |
|---|---|---|
| 700 bytes cut off the end of the state file (inside the history), container started, 10 restarts | the timer, unattended | chain answers again 84 s after the break, block 2963 as before |
| file cut to 3 MB (inside the blocks), container restarting | the unit, started by hand | restored from `last-good.json`, chain answers 8 s later, block 2963 |

After both: code at the token and the escrow, `uni-journey.service` `VERDICT: ok`, the process at 56 MB under its
1 GB cap. The two broken files of the proof are in the keep folder as `unreadable-*.json`; the guard keeps the two
newest of those.

## Still open

- The container still starts with `--preserve-historical-states` and still writes its state in place. The guard
  bounds the growth and repairs a cut; it does not prevent one. Removing the flag means recreating the hardened
  container and was not done.
- A restore goes back to the last good copy, at most ten minutes old. On a test chain that is acceptable.
- factory-vps had 6.4 of 7.9 GB of memory in use when this was written, and no swap. The kill that started this
  can hit another process next time.
- The alerter learns of a dead chain only through the buyer journey, every six hours. The guard's `status.json`
  is not read by it yet.
