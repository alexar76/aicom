# Hub home page and /start in English by default, six hubs · 22 December 2026 UTC

Owner, 22 December, after the 3.26.4 roll left these pages out: «Это нужно отдельно посмотреть и выкатить отдельно. - ок».
Main `b6ac48320` (21 December, owner: «английский по дефолту») stopped the hub's home page (`terminal-home.html`) and
`/start` (`aimarket_hub/static/start.html`) from picking the language of the visitor's browser: the address
(`?lang=`) or a choice the visitor stored, then English.

## What each hub ran, and what it got

The hubs do not run one home page. Before this roll (sha256 of `/app/terminal-home.html`):

| Variant | Hubs | What it is |
|---|---|---|
| `apex` `5fa356fc…` | modelmarket.dev | main at `9af882a74` (the parent of `b6ac48320`) |
| `b814` `b814ba27…` | hunt, uni, attested, Independent (its venv's `static/ui/terminal-home.html`) | an older page: no favicon link, no "Everyday tools" and `/services` links, no Ni Biashara carrier entry, no Tutu `mmq` quote tagging |
| `4126` `41263085…` | hub.modelmarket.dev | like `b814` but with the Tutu quote tagging |

Main's page links `/favicon.svg` and `/services…`, which answer 404 on the five hubs other than modelmarket.dev
(checked 06:30 UTC). So:

- modelmarket.dev got main's file (its running page differed from main only by the language hunk);
- the others kept their own page with only the language hunk of `b6ac48320` applied (`patch`, clean on both);
- `start.html` was main's parent on all six (`cd449f84…`) and got main's file.

`expect.txt`: per variant, the running hash and the new hash. `build_pages.sh CONTAINER VARIANT NEW_TAG` checks the
running pages, builds one `COPY` layer on the running image, checks the new pages, and checks in the new image that
the page the hub serves is `/app/terminal-home.html`, that neither page reads `navigator.language`, and that the hub
is 3.26.4. `indep_pages.sh` does the same on a copy of Independent's venv. `roll_hub.sh` / `roll_apex.sh` are the
3.26.4 kit's (backup name `pre-pagesen`), with `rollout_container.py` and `service_env.py` copied from it.

## Rollout

| Hub | UTC | Image / venv | Rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`) | 06:39:59 | `modelmarket-hub:3.26.4en-20261222` | `modelmarket-hub-security-prev-1797921599925464447` | `modelmarket-hub-pre-pagesen-20261222T063959Z.db` 2.4M |
| hunt (`signal-hunt-hub-1`, PG) | 06:40:21 | `hub-3264en-20261222:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797921622023407611` | `signal-hunt-hub-1-pre-pagesen-20261222T064021Z.dump` 414K |
| uni (factory-vps `modelmarket-hub-uni`) | 06:41:15 | `hub-3264en-20261222:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797921677647718750` | `modelmarket-hub-uni-pre-pagesen-20261222T064115Z.db` 130M |
| hub.attestedmemory.net (`attested-memory-hub-hub-1`, PG) | 06:41:29 | `hub-3264en-20261222:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797921690333473351` | `attested-memory-hub-hub-1-pre-pagesen-20261222T064129Z.dump` 488K |
| independentai.network/hub (venv) | 06:41:48 | venv `hub-3264en-20261222`, drop-in `zzzzzzzzzzzzzzzzzzzzzzzzz-hub-3264en-20261222.conf` (25 z) | `bash indep_pages.sh rollback` (back to `hub-3264-20261221`) | none |
| modelmarket.dev (factory-vps `modelmarket-hub`) | 06:42:54, right after a payout run, borrower themis only | `modelmarket-hub:3.26.4en-20261222` | `modelmarket-hub-security-prev-1797921775187483393` (themis: `themis-security-prev-1797921775187483393`) | `modelmarket-hub-pre-pagesen-20261222T064254Z.db` 8.2M |

The first canary attempt (06:39:33) stopped before the swap: the kit lacked `service_env.py`. It left one extra
database copy, `modelmarket-hub-pre-pagesen-20261222T063933Z.db` (2.4M, competing-lab), kept with the others.

## Checks

- Health 3.26.4 on all six; restarts 0; no tracebacks; attested and Independent: no PoolTimeout, no `never released`.
- The payout run after the apex swap: 06:43:57 UTC, `Result=success`.
- `/` on each hub (hunt on 127.0.0.1:9084, its public `/` is the game): `return 'en';` present, `navigator.language`
  absent. `/start`: 200 and no `navigator.language` on the five that serve it (hunt answers 404 there, as before).
- `verify_live.py` (ARD 1.0 client from outside): six hubs OK, 42 checks each (uni 33).

## Not done

- The page variants stay apart: `b814` and `4126` lack the favicon, `/services` links, the Ni Biashara entry and
  (b814) the Tutu quote tagging that modelmarket.dev has. Whether the other hubs should get those is a product
  question (the links need pages those hubs do not serve); this roll did not change it.
