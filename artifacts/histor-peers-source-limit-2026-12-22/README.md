# Cross-check source limit 16 MB → 64 MB on the HISTOR host, 2026-12-22

Owner: «подними лимиты». Code: main `95c134760` (`histor/histor/peers.py`, `histor/deploy/peers_check.sh`).

**Why.** MCP Transparency Log's daily list was 16,491,361 bytes on 22 December; the limit was 16,777,216. It gains
about 1,000 rows (0.22 MB) a day, so the comparison would have ended in an error about 24 December. mcpwatch: 11.4 MB.

**Installed 08:47 UTC on `histor-new`** (HISTOR itself not restarted, image unchanged):
- `/opt/histor/histor/peers.py` and `/usr/local/sbin/histor-peers` = main's files;
- drop-in `/etc/systemd/system/histor-peers.service.d/70-runner-module.conf` sets `HISTOR_PEERS_RUNNER_MODULE`, which
  mounts that `peers.py` over the image's copy. Remove the drop-in when the image carries the 64 MB limit; until then a
  later change of `histor/peers.py` in an image is hidden by the mount.

**Checked.** Installed script with the service's environment, real file, 60 rows, output to a temporary folder: 27
agree, 0 disagree, exit 0. The same file doubled (32,982,722 bytes): the image's code refuses it ("larger than 16777216
bytes"), the mounted code reads 149,746 rows with 1 GB of memory. A synthetic 60 MB list peaked at 394 MB (on the Mac).
The daily run with this code is 12:00 UTC; the first one is not covered by this record.

**Rollback.** `/root/peers-limit-20261222/`: `peers.py.before` → `/opt/histor/histor/peers.py`, `histor-peers.before` →
`/usr/local/sbin/histor-peers`; delete the drop-in; `systemctl daemon-reload`.
