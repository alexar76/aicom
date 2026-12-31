# Hub 3.27.0 on seven hubs · 26 December 2026 UTC

Owner: «Да, выкатывай». The release is everything in main's hub package since 3.26.9's sources (`41a8cde12`..`8784b9fd6`),
13 files:

| Change | Commit | Ran before this roll |
|---|---|---|
| Receipt binding version 3: the binding names its canonicalization (RFC 8785) and media type; asked for with `X-Receipt-Binding-Version: 3` | `4f56291c3` | nowhere |
| A route sold on several networks is judged by the network its paid test was made on (delivery floor stays off) | `6148708ea` | nowhere |
| Free-call counters go after 15 days, addresses of the hourly limit after an hour, the hub's log names no caller address | `c59057222` | modelmarket.dev only |
| A provider whose name resolves too slowly is a 502 | `f34202a83` | the six public hubs, not MOMUS's copy |
| Version 3.27.0 | `8784b9fd6` | nowhere |

No setting was added by the roll itself, no migration. Version 3 became the default 20 minutes later, on a separate
word of the owner: see "Version 3 as the default" below. Release note: `aimarket-hub/docs/release-3.27.0.md`; the design and its
limits: `artifacts/hub-receipt-binding-v3-2026-12-26/README.md`.

## How

The slow-DNS kit of this morning with a new tree. `sync_tree.sh` takes the 13 files and writes `expect.txt`: the hubs
were not alike (modelmarket.dev ran the three retention files, MOMUS's copy had no slow-DNS fix), so every version a
file had in main since 3.26.9 is allowed before, and main's is required after. Before the build the 13 files of all
seven hubs were read: each was one of those versions, none unknown. `build.sh` lays the tree as one `COPY` layer on the
image each container ran; `smoke.py` runs offline in the new image (builds and verifies a version 3 binding against
digests written out by hand, the media type rows, the fall back for an integer beyond 2^53 − 1, the routes) and fails
on the old one at the version line. `indep.sh` copies Independent's running venv `hub-dns502-20261226` to
`hub-3270-20261226` (11 files differ there); its drop-in (31 z) sorts after the slow-DNS one.
`roll_momus_copy.sh` is the copy's own build, rehearsal and switch.

Tests on main: whole hub suite 4,968 passed, 71 skipped, 0 failed (before the version commit); the version, manifest
and health tests after it, 236 passed.

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| MOMUS's copy (`ecosystem-aimarket-hub-1`, admin-vps), after a rehearsal on a copy of its data | 15:49:46 | `ecosystem-aimarket-hub-1-security-prev-1798300187073181861` |
| hub.modelmarket.dev | 15:52:09 | `modelmarket-hub-security-prev-1798300330483360069` (competing-lab) |
| hunt.modelmarket.dev | 15:52:39 | `signal-hunt-hub-1-security-prev-1798300360740557112` |
| uni.modelmarket.dev | 15:52:56 | `modelmarket-hub-uni-security-prev-1798300378685778477` |
| hub.attestedmemory.net | 15:53:13 | `attested-memory-hub-hub-1-security-prev-1798300394910619745` |
| independentai.network/hub | 15:53:31 | `bash indep.sh rollback` (venv `hub-dns502-20261226`) |
| modelmarket.dev | 15:55:29, right after a payout run, only THEMIS in its namespace | `modelmarket-hub-security-prev-1798300530499519929` (factory-vps) |

Database copies: `/root/hub-backups/*-pre-3270-20261226T15*`; Independent's roll makes none. Host copy of the kit:
`/root/hub-3270-20261226`.

## After

- 13 of 13 files equal main in all seven; health `ok` 3.27.0 everywhere; restarts 0, no tracebacks. The two error lines
  at each start are the crawler's usual 404 from two outside peers, the same lines as in the previous container.
- `snapshot.py` before and after (`before.txt`, `after.txt`) differs only in the version on all six public addresses.
- Payout run 15:56:32 success; THEMIS healthy in the new namespace.
- **`live_check.mjs`, a stranger's check with Node alone**, on a real free call (HISTOR's recent changes, routed):
  without the header the binding is version 1 as before; with it version 3 comes back, both digests are recomputed
  from the parsed body, the signed bytes are rebuilt and the Ed25519 signature verifies under the key the hub
  publishes; the hub's own `/receipts/verify` agrees with the observed `Content-Type`, gives no media type row when
  none is sent, and does not match `text/html`. 14 of 14 on modelmarket.dev, hub.modelmarket.dev, hunt.modelmarket.dev,
  hub.attestedmemory.net, independentai.network/hub and on MOMUS's copy (through a tunnel).
- **uni.modelmarket.dev was not checked on a delivered answer.** Its catalogue has no free capability and nothing was
  paid. Checked there: the image smoke, 13 of 13 files, the running code inside the container (3.27.0, version 3
  known, default the earlier form), and an unpaid call with the header still answers 402 `payment_required`.

## Version 3 as the default · 16:12-16:15 UTC

Owner: «Да, по умолчанию». `AIMARKET_RECEIPT_BINDING_VERSION=3` on all seven hubs: a buyer who names no version now gets
version 3, and `X-Receipt-Binding-Version: 2` asks for the earlier form. `set_default.sh` swaps the container onto the
same image with that one variable (`rollout_container.py --set`; future rolls with this tool carry it over);
`set_default_indep.sh` adds a drop-in of its own, `binding-v3-default-20261226.conf`, beside the ExecStart one. No code
changed, so no database copy was made.

| Hub | Set (UTC) | Back to the earlier form |
| --- | --- | --- |
| MOMUS's copy | 16:12:36 | `set_default.sh ecosystem-aimarket-hub-1 http://127.0.0.1:9083/ai-market/v2/health --undo` |
| hub.modelmarket.dev | 16:13:15 | `set_default.sh modelmarket-hub http://127.0.0.1:9083/ai-market/v2/health --undo` (competing-lab) |
| hunt.modelmarket.dev | 16:13:48 | `set_default.sh signal-hunt-hub-1 http://127.0.0.1:9084/ai-market/v2/health --undo` |
| uni.modelmarket.dev | 16:14:01 | `set_default.sh modelmarket-hub-uni http://127.0.0.1:9183/ai-market/v2/health --undo` |
| hub.attestedmemory.net | 16:14:13 | `set_default.sh attested-memory-hub-hub-1 http://127.0.0.1:9084/ai-market/v2/health --undo` |
| independentai.network/hub | 16:14:24 | `set_default_indep.sh --undo` |
| modelmarket.dev | 16:15:25, after a payout run, only THEMIS in its namespace | `set_default.sh modelmarket-hub http://127.0.0.1:9083/ai-market/v2/health,http://127.0.0.1:9460/health --after-payout --undo` |

After: inside every container the hub reports 3.27.0 with default 3; restarts 0, no tracebacks, no `receipt binding failed`
line; the public snapshot (`after-default.txt`) equals the one after the roll; payout run 16:16:33 success, THEMIS healthy.
`EXPECT_DEFAULT=3 node live_check.mjs` passes 16 of 16 on modelmarket.dev, hub.modelmarket.dev, hunt.modelmarket.dev,
hub.attestedmemory.net, independentai.network/hub and on MOMUS's copy: without the header version 3 comes back, with
`X-Receipt-Binding-Version: 2` the earlier form, which the hub's verifier still accepts. uni.modelmarket.dev again only
from inside (no free capability).

What this changes for others:

- A checker written against versions 1 and 2 that calls our hubs live now receives `v: 3` unless it sends
  `X-Receipt-Binding-Version: 2`. The two known ones (viftode4, nutstrut) worked on stored answers of 14 December,
  which do not change. Nobody was told in the thread; the header is in spec §7.3.9 and in the guide.
- The MCP tools return version 3 too: they follow the hub's default.
- An answer with an integer beyond 2^53 − 1 still gets the earlier form.
- Canonicalizing costs more than the earlier rule: 2 ms for a 16 KiB answer, 10 ms for 165 KiB, 55 ms for 834 KiB
  (measured on the Mac; the earlier rule took 0.4, 1.1 and 5.7 ms).
- MOMUS's copy shows a bare image id in `docker ps` (its swap was made before the script named the tag); it is the
  same image `momus-hub-copy:3.27.0-20261226`.
- Seven more stopped `*-security-prev-*` containers (six hubs and the copy; Independent has none).

## Left as it is

- `external_services.py`, `landing.py`, `static/llms.txt` stay older on the five hubs other than modelmarket.dev, as
  since 3.26.9: apex-only content, not part of this release.
- The retention change now runs on the six other hubs too. It deletes free-call counters untouched for 15 days at
  start and every 10 minutes; what it removed on each was not counted.
- PyPI and the GitHub mirrors of `aimarket-hub` and `aimarket-protocol` do not have 3.27.0 or the version 3 vector.
- The stopped `*-security-prev-*` containers of earlier rolls were not touched; this roll added seven.
