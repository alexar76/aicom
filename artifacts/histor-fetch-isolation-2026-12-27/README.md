# HISTOR package installation isolation

Verified on 27 December 2026 on `competing-lab`, `pingblip` and `my-vps`.

Before the rollout, a trusted gVisor canary on the `histor-fetch` bridge reached a private address on the worker and TCP port 853 on the public DNS resolver. The separate `histor-observe` network already allowed its own protocol trap and blocked external traffic.

The rollout from main `e9a87853b` installed a bridge-scoped nftables table, its systemd service and timer, and the observer change that requires a recent root-owned verification of the exact Docker network ID. The worker's main firewall and the existing observation-network firewall were outside the rollout. All three live observer files had the same previous digest (`bf8fe5b8`, main `1d0de3dc7`). This rollout also picked up the intervening pagination change in main `dcd91ed16`. Each observer restarted individually while its package slots were idle.

| Check from trusted gVisor container | competing-lab | pingblip | my-vps |
| --- | --- | --- | --- |
| Fetch network TLS to npm, PyPI and Python wheel CDN | Pass | Pass | Pass |
| Fetch network TCP to configured DNS | Pass | Pass | Pass |
| Fetch network denies host service, private and link-local addresses, and public TCP 853 | Pass | Pass | Pass |
| Packet counter increases for host input, nonpublic addresses and the port filter | 3, 6, 3 | 3, 6, 3 | 3, 6, 3 |
| Observation network reaches its trap and denies public internet and worker API | Pass | Pass | Pass |
| Pinned HTTPS self-test reports `fetchEgress`, gVisor, tracing and DNS all available | Pass | Pass | Pass |

The test ran from `4.19.0-gvisor` containers. The observation self-test found no missing traced syscalls. The local HISTOR test suite passed with SQLite and localhost integration tests. PostgreSQL cases were skipped locally.

Live hashes were identical on the three workers.

| File | SHA-256 |
| --- | --- |
| `/usr/local/sbin/histor-fetch-firewall` | `8852a07f9e3214e58a1a7d8d84786a8fca794d08c67cd7bb333d200e4d365bc1` |
| `/usr/local/bin/histor-observe` | `78402ebfb648e262e41e692d9a606684117d113b3e9626c1c1e1c0a0d199340b` |
| `/etc/systemd/system/histor-sandbox.service` | `1fe901bb68368c0f5dcd5b617710e83c57647b56c11f37906cc7180f3bb05c2f` |
| `/etc/systemd/system/histor-fetch-firewall.service` | `ea8c66a17547ee3ce3dd0a41ad71498eea73eaad9dacbf0af0fe65f0dad39909` |
| `/etc/systemd/system/histor-fetch-firewall.timer` | `5641f67bd6a372e93022f0b6195d37eae227913a84620ea446fc1da2457c8928` |

The per-worker rollback copy is in `/var/lib/histor-fetch-rollout-20261227/prior`. The separate VM preparation on `pingblip` stopped before boot after the decision to use the production worker pool. Its staged files remain in `/var/lib/version-lab/vm-20261227`.

## MOMUS pin, 28 December 2026

The rollout changed `/usr/local/bin/histor-observe` on the three workers and left MOMUS's pin at the earlier observer
(`bf8fe5b89eb7d4316c0a47b34378214aad7bff90279c838d71dc614f54896ddf`). The daily quality run of 28 December 03:27 UTC
(`20261228T032700`) failed: the three smoke cases ended incomplete with `ValueError`, and the alert "The MOMUS
quality gate failed" stayed open from 03:33 UTC. Development, holdout and candidate suites passed in that run.

Fixed on 28 December at 09:37 UTC, on the owner's word («Да, закрепи»):

| Step | Result |
| --- | --- |
| Observer hash on `competing-lab`, `pingblip`, `my-vps` | `78402ebf…` on all three, equal to main |
| Fixtures hash on `competing-lab` | `0f94b16b…`, equal to the pin, unchanged |
| `/etc/momus-quality/config.json` on the MOMUS host | `observerSha256` set to `78402ebfb648e262e41e692d9a606684117d113b3e9626c1c1e1c0a0d199340b`; nothing else changed |
| Copy of the earlier file | `/etc/momus-quality/config.json.pre-observer-bf8fe5b8-20261228` |
| Run `20261228T093727` (2 min 30 s) | passed: behaviour 72 of 72, no missed, no false positives, none incomplete; development 250 attacks and 6 benign, holdout 24 and 24, 20 candidates, all without a miss |

To undo: copy the earlier file back and start `momus-quality.service`; with the observer above still on the workers
that run fails again, so the observer has to go back first (`/var/lib/histor-fetch-rollout-20261227/prior`).

`histor/sandbox/install.sh` now prints the earlier and the new hash when it replaces the observer, and
`histor/docs/operations.md` says that the pin moves in the same step. This is the third time the pin was missed
(12 October, 14 November, 27 December).
