# WAL host (108.165.236.84, historbackup.com): drop dead tunnel sessions — 2026-12-14

Owner: «Yes, set it» (after the investigation of the WAL tunnel drops).

Cause of the drops: the provider's hypervisor stops the VM. Kernel log: soft lockups of 22–130 s in plain memory
copies and "clocksource: Long readout interval" of 81–174 s on 2026-12-11 07:27–07:48 UTC (during the first base
backup) and 2026-12-14 05:05–05:07 UTC; virtio drm "vblank wait timed out" at 07:01, 07:06 and 07:40 UTC. The host is
otherwise idle (CPU 99 % idle, disk 48 %). After a stop, HISTOR's reverse tunnels (`histor-wal-tunnel`,
`histor-log-v2-wal-tunnel` on the HISTOR host) time out and reconnect, but sshd there had `ClientAliveInterval 0`, so the
dead session kept its `PermitListen` port (15432 / 16432) and reconnects failed with "remote port forwarding failed"
for up to ~6 minutes (15 attempts 07:08–07:14 UTC).

Change (07:42 UTC): in `/etc/ssh/sshd_config.d/01-histor-wal-tunnel.conf` and `02-histor-log-v2-tunnel.conf`, inside
each `Match User` block after `ForceCommand`:

    # 2026-12-14: drop a dead tunnel within ~30 s so its PermitListen port frees for the reconnect
    ClientAliveInterval 10
    ClientAliveCountMax 3

`sshd -t` passed; `sshd -T -C user=…` shows 10/3 for both tunnel users and 0 for root (unchanged); `systemctl reload
ssh`. Both tunnels were restarted from the HISTOR host so the new sessions carry the setting; both standbys streaming,
lag 0, root login checked after the reload.

Rollback: originals in `/root/sshd-keepalive-20261214/` on the WAL host; copy back, `sshd -t`, `systemctl reload ssh`.

Not fixed by this: the VM stops themselves (provider). During a stop the standby lags and HISTOR's WAL gate defers heads.
