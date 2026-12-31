# Hidden paths answer 404 on the single-page sites of six hosts · 25 December 2026 UTC

Owner: «Правило nginx — разложу правило скрытых путей на три сервера с проверкой; HISTOR и хаб не трогаю» (the offered
step, chosen by him). The rule and why: `artifacts/growth-points-2026-12-25/README.md`, section 4.

## What went out

- `/etc/nginx/snippets/hidden-paths.conf` (`5791a12a…`): a path with a segment that begins with a dot is 404, except
  `/.well-known/`.
- `/etc/nginx/snippets/seo-crawl-defaults.conf` (`d0dafbf1…` → `f070cd15…`), which includes it. Every site that has the
  shared snippet gets the rule through it.
- On factory-vps, three lines in the HTTPS block of `sites-available/magic-ai-factory.com`. That file differs from the
  template in `main`, so `patch_site.py` edits it in place.

No container, no hub program and no HISTOR file was touched. The second hub's site (`hub.modelmarket.dev`) has the
shared snippet, so nginx in front of it now answers hidden paths; its own two (`= /.aicom/backup-status.json`,
`= /.aicom/hestia-guard.json`) are exact locations and win over the rule.

## Rollout

Before each: `nginx -t` passed, the live shared snippet equalled `main` before the change, no dot-path location that a
regex one would shadow. `snap.sh` asked twelve paths of every site from the host itself, before and after.

| UTC | Host | Sites with the rule | Rows compared | 200 → 404 |
|---|---|---|---|---|
| 10:11 | competing-lab | 5 | 60 | 9: use, warden |
| 10:13 | admin-vps | 3 | 36 | 15: logos, momus, oracles |
| 10:18 | factory-vps | 12, `magic-ai-factory.com` among them | 156 with `modelmarket.dev`, which has no rule | 22: dolos, pulse, service-mesh, survey, magic-ai-factory.com |

No other status changed. On the other sites a hidden path was 404 already; only the size differs, since nginx answers
now and not the app. Home pages, `/robots.txt`, `/sitemap.xml` and `/.well-known/` are as before. The full answers are
in `answers-<host>.txt`.

Checked again at 12:10: the same status in all 252 rows (two home pages changed size, live content), `nginx -t` passes
on the three hosts. From another server nine addresses on factory-vps answered 200. The first check from the Mac
showed nothing: its DNS did not resolve at that moment. No alert since the roll.

## Who asked for such paths

- factory-vps, 14 days: scanners, and our own monitor (`/.aicom/…` on `modelmarket.dev`).
- competing-lab and admin-vps: the first count said 0 and was wrong. Their log lines begin with the site name, and the
  script parsed none of them. Counted again after the roll (4.2 million lines): scanners, and the alerter on
  `hub.modelmarket.dev/.aicom/…`, which still gets 200. No reader lost a page.

## The five sites left out, done the same day

After the first roll every name in the nginx files of five hosts was asked for `/.git/HEAD` from the host itself. Five
sites still answered 200, each with the page any unknown address gets (hashes compared: nothing leaked). Owner: «Ставь
на пять». Kit `five-more/`, on the hosts `/root/nginx-hidden-paths-five-20261225`.

| UTC | Host | Site | How |
|---|---|---|---|
| 12:14:21 | competing-lab | `pantheon.modelmarket.dev` | include in its HTTPS block; the template in `pantheon/deploy/nginx/` has it too |
| 12:14:22 | attested | `iot.modelmarket.dev` | the new shared snippet, which it includes |
| 12:14:22 | attested | `monitor.attestedmemory.net` | include in its block of `sites-available/attestedmemory.net` |
| 12:14:20 | indep | `monitor.independentai.network`, `relay.independentai.network` | include in each file |

Fourteen paths of eleven sites were asked before and after (154 rows): 24 went from 200 to 404, all hidden paths of
these five sites, and no other row changed. The edits were first tried on copies. Ten ordinary addresses answered 200
from outside. In the logs of attested the only program that reads a hidden path is our alerter
(`= /.aicom/backup-status.json` on iot, an exact location, still 200); on indep there is none besides scanners.

A second pass at about 12:20: no site answers 200 on `/.git/HEAD` on competing-lab, admin-vps, factory-vps, attested,
indep, histor-new and pingblip.

## skopos-vps, done the same day

Its nginx runs from a container (`metis-nginx`) with its own configuration, so the passes above did not see it, and an
earlier version of this record wrongly implied it has nothing to change. Eleven names there answered 200 with their home
page (hashes compared: nothing leaked). Owner: «Ставь и там».

- The container mounts one file, `/opt/metis/deploy/nginx.conf`, and no snippets folder, so the rule is written into each
  of ten HTTPS blocks: metis, skopos, desk (with www.desk), tideline, solrecord, seamark, plinth and smokeproof under
  `modelmarket.dev`, `emberlinedesk.com`, `demo.openazimuth.com`. The file is rewritten in place: a file moved over it
  has another inode and stays unseen in the container.
- Before: `nginx -t` passed and the workers had loaded the file as it stood (both of 21 December), so the reload brought in
  nothing else. The edit was tried on a copy: 20 lines added, none removed.
- 12:21:50 UTC: applied, the container kept running. Sixteen paths of thirteen names before and after (208 rows): 55 went
  from 200 to 404, all hidden paths; no other row changed. Ten ordinary addresses answered 200 from outside. No alert.
- `metis/deploy/nginx.conf` and `cite-desks/deploy/nginx.desks.conf` carry the rule too, and
  `tests/test_nginx_hidden_paths.py` checks every site block of both.

The `openazimuth.com` and `demo.openazimuth.com` blocks there were removed later the same day
(`artifacts/skopos-vps-openazimuth-block-2026-12-25/`). After that, do not roll this kit back on skopos-vps: its copy of the
file brings them back.

Kit `skopos-vps/`, on the host `/root/nginx-hidden-paths-skopos-20261225`; the way back is `./skopos.sh rollback`.

On any further host copy `hidden-paths.conf` first: the new shared snippet includes it, and `nginx -t` fails without it.

## The way back

`/root/nginx-hidden-paths-20261225/apply.sh rollback` on the host: restores the files kept beside it, tests, reloads.
For the five sites: `/root/nginx-hidden-paths-five-20261225/five.sh <host> rollback`.
