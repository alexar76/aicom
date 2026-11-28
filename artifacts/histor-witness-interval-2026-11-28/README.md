# witness.gdbsecurity.com refused every second push — cause and fix, LIVE 2026-11-28 14:14Z

**What was seen.** From 22 November, with the push every 15 minutes, this witness cosigned 48–49 pushes a day and
answered 46–47 with `429 (rate limit of 144 requests per day exceeded)`; the other six never refused. Owner, 28.11:
«посмотри», then «Да, выкладывай».

**Cause.** The witness also follows the log by itself. Its own description says so
(https://witness.gdbsecurity.com/about : a log that serves its checkpoint and tiles at `https://<origin>/` is polled
"on its own schedule as well as accepting pushes"), and the log's access log shows it: user agent `kt-witness/0.1`,
724 reads of `/log/checkpoint` and 2,295 tile reads between 00:00 and 14:00Z on 28 Nov, one checkpoint read about
every 70 seconds. So when a push arrives the witness already holds a newer size than the one last sent: the first
request is answered 409 with that size and only the second is cosigned. Two requests per cosignature, and the
witness counts both against the log's 144 a day:

| Day | Pushes | Cosigned | Refused (429) | Other | Cosigned x 2 + refused + other |
|---|---|---|---|---|---|
| 11-22 … 11-25, 11-27 | 96 | 49 | 46 | 1 | 145 |
| 11-26 | 96 | 48 | 47 | 0 | 143 |

(The limiter's day is not the calendar day, hence one either side of 144.)

**Fix (main 7631db96a).** `witness-submit` takes `min_interval_s` per witness (state key `<url>#asked`); a run that
leaves the witness out says so and is not a failure, and a 409 that leads to a second request is reported. The
staging list asks this witness at most every 1,500 s, which is every second run: 48 cosignatures a day as before,
96 requests, no refusal.

**Rollout (HISTOR host `/root/histor-witness-interval-20261128`, `kit/apply.sh`).** The push runs throw-away
containers from the tag `latest`; the application keeps its image by id and was not restarted. 14:14:41Z:
`latest` → `histor-histor:witness-interval-20261128` = `sha256:73a39271…` (the running image `ff8a4522…` plus
`cosign_cli.py`), witness list installed, `/opt/histor` synced. Rollback: `apply.sh rollback` (the tag back on
`ff8a4522…`, the previous list and file).

**After.**
- 14:15Z: "holds size 3796534, not the size last sent; asked a second time", cosigned; 8 lines stored at 3,796,535.
- 14:30Z: "asked 14 min ago, at most every 25 min; left out of this run"; 7 lines stored.
- 14:45Z: second request again, cosigned; 8 lines stored. No 429 in the three runs; exit status 0; application healthy
  on `ff8a4522…`.

**Not done.** Nothing was sent to the witness's operator. A cosignature from it still costs two requests; one
request would need the size it holds, which is not published.
