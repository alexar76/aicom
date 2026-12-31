# UNI chain guard

Keeps the UNI bubble's own chain (container `anvil-uni` on factory-vps, RPC `172.17.0.1:8546`) from staying down
when its state file is cut. Written after the outage of 30 December 2026
(`artifacts/uni-chain-repair-2026-12-30/README.md`).

- `aicom-uni-chain-guard run` every two minutes (`aicom-uni-chain-guard.timer`): takes a good copy of the state
  without its history member, puts it back when the file is unreadable, writes the file back without history when
  the container cannot load it or when it grows past 48 MB.
- `aicom-uni-chain-guard check`: is the chain answering, is there a good copy.
- Copies and `status.json`: `/var/lib/aicom/anvil/anvil-uni-keep/`. Journal: `journalctl -u aicom-uni-chain-guard`.
- It never starts a container that somebody stopped on purpose (clean exit and a readable file).
- Settings by environment: `UNI_CHAIN_STATE`, `UNI_CHAIN_KEEP`, `UNI_CHAIN_RPC`, `UNI_CHAIN_CONTAINER`,
  `UNI_CHAIN_MAX_STATE_MB` (48), `UNI_CHAIN_SNAPSHOT_EVERY_S` (600), `UNI_CHAIN_MISSES` (3).

Install: copy this folder to the host and run `install.sh` as root. Tests: `tests/test_uni_chain_guard.py`.

It does not cover the other test chain, the monitor's demo chain inside `alien-monitor`; that one has its own
protection in `alien-monitor/backend/universe.py`.
