# DIOSCURI: HISTOR's weekly numbers go to Bluesky — rollout 2026-12-03

Owner, 2026-12-03: «Да, выкладывай» to redeploying DIOSCURI so that the weekly page of HISTOR
(`histor.modelmarket.dev/weekly/<week>`, feed `/weekly/feed.xml`) is announced by itself.

Change (aicom main 8361b2f78): `KERYX_NUMBERS_FEED_URL` arms a second Atom relay beside the blog relay. Each entry
goes out once to the armed sinks as its title and its link, with no "New on the blog" in front; delivery state is
`keryx-numbers.json`, apart from the blog relay's file. Tests: `test/keryx-blog.test.ts` 9 passed; whole suite on
main 393 passed.

How it went out. The host tree on admin-vps is not built from; the practice there is a compiled file over the running
image. Both trees were compiled here (`tsc`, main before the change and main now) and compared with the 65 `.js`
files of the running container: the container equalled main-before-the-change in all but one, `mnemosyne/chunker.js`
(the HTML-stripping hardening of 2026-11-30, never rolled out), and the change itself touches three files. The image
`aicom-security:dioscuri-numbers-20261203` is the running `dioscuri-bsky-20261113` (cb6af09c) plus those four files
(`dist/`, `expect.txt`), so the container's code now equals main. `.env` gained
`KERYX_NUMBERS_FEED_URL=https://histor.modelmarket.dev/weekly/feed.xml`; the compose pin names the new tag.
`smoke.mjs` ran in the new image without a network (passes) and in the old one (fails, as it must).

Switched 13:49–13:51 UTC, image 8a249801 (`switch.log`): healthy, Telegram and Discord adapters up, knowledge base
synced, "KERYX blog relay armed" and "KERYX numbers relay armed" in the log, no error line. The first poll recorded
its baseline: week 2026-W48 is marked delivered and was not posted. The account still has 93 posts. The first post of
this relay is due after Monday 2026-12-07 00:00 UTC, when week 2026-W49 is over; it has not been seen yet.

A mistake on the way: the first run of `switch.sh` (13:43 UTC) rolled a good switch back. Its check was
`docker logs dioscuri | grep -q …` under `pipefail`; `grep -q` closes the pipe at the first match and the pipeline
reads as failed. The bot restarted three times in all (about two minutes each to healthy). The script now writes the
log to a file first.

Rollback: `/root/dioscuri-numbers-20261203/switch.sh rollback` on admin-vps (the compose file and `.env` as they were
are in that folder; the image tag `aicom-security:dioscuri-bsky-20261113` is kept).

## MOMUS was left unbound by the HISTOR rollouts of 2026-12-02/03

Found while reading the open alerts before this rollout: "The daily MOMUS quality run has not run". The run of
03:31 UTC stopped at once with "Production image changed outside the guarded SKOPOS path". MOMUS's live evaluation
(admin-vps) is bound to the digest of the image production HISTOR runs, and every HISTOR image switch must be
followed by `skopos-warden-quality rebind`. After the rebind of 2026-12-02 06:20 UTC (to 7c25667f) eight more images
went live on HISTOR — seven of this session (11796f9f, 676a8f70, 3d17c550, 5bb6a289, ab98c76e, 1ad6ceb3, 18e89b8b), one
of another (12301d60) — with no rebind.

Fixed 13:39–13:41 UTC: the live image 18e89b8b was streamed to admin-vps (`docker save | docker load`), `rebind`
accepted it (the vendored WARDEN is byte-identical, build 18221b00…), and `momus-quality.service` was started by
hand: run 20261203T134045, status passed. The alerter closed the alert at 13:50 UTC ("was broken for 4h" by its
count; the missed run was ten hours earlier). `scripts/ops/histor-momus/rebind.sh` now does the copy and the rebind
in one step and is to be run after every HISTOR image switch.
