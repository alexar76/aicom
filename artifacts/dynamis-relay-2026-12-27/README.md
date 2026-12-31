# DYNAMIS relay and store on main `fb23cb4f3` · 27 December 2026 UTC

Owner: «Что ещё не сделано - делай». Both containers on competing-lab ran `dynamis-server:relay0216-e24e565fe`, main's
state of 14 December. They now run `dynamis-server:relay-fb23cb4f3`, main's state today: 44 files, seven of them changed
(`app.py`, `attest.py`, `fit.py`, `private.py`, `store.py`, `web/earnings.js`, `web/site.js`).

| Change | Commit |
|---|---|
| A confidential-GPU token is checked against the digests and the nonce it was asked with | `fb23cb4f3` |
| A paid quote goes to the cheapest ready provider; ceiling 20 USD per million output tokens; one stalled buyer no longer closes a provider's tunnel; `/v1/match` no longer answers 500; internal store models are closed to outside callers; a store model can be deleted during a pull | `2052f7608` |
| The site opens in English | `b6ac48320` |

The last two were in main since mid-December and had not been rolled; they went along (rule: the roll takes what main has).

## How

`roll.sh build` lays main's package as one `COPY` layer after checking the running files against `before.sha` (both
containers) and the new image against `next.sha`; `rehearse` starts it on a copy of the operator's folder without a
network; `switch` changes the two image lines in `/opt/dynamis/docker-compose.yml` and goes back by itself if a check fails.

## After

- Switched 07:13:32 UTC. Both containers healthy, 44 of 44 files equal main, restarts 0, no tracebacks.
- Both GPU computers reconnected and serve; four placements ready, as before.
- 07:27 UTC: one short trusted request to each computer from ARGUS's container through the relay: 200 "ready" from
  `pe8e60d2…` in 0.8 s and from `pe28fa3e…` in 1.3 s. The same address without a token answers 503, as intended.
- **Not checked:** a paid call by an outside buyer.

Rollback: `bash /root/dynamis-relay-20261227/roll.sh rollback`.
