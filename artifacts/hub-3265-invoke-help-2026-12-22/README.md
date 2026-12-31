# Hub 3.26.5: GET on the invoke address answers how to call, /customers moves home · 22 December 2026 UTC

Owner, 22 December: «Две мелочи на сайте: вместо 405 на invoke — понятная страница со ссылкой на документацию, для
/customers — редирект. - исправь», then «выкатывай хабы».

## Why

nginx logs on factory-vps (48 h to 22 December 17:00 UTC):
- Two visitors from Bing opened `GET /ai-market/v2/invoke` and got a bare `{"detail":"Method Not Allowed"}`.
- GETs on the same address also came with the hub's own manifest, `/ai-catalog/v1/capabilities.json`,
  `/discovery/resources`, `/ard/v1/agents` and atlas pages as referrer: agents following the address with GET.
- `/customers` was 404 for a Google visitor (and for crawlers since 12 December; it answered 200 on 10 December).

## What changed (hub_routes/pages.py, version 3.26.5)

- `GET /ai-market/v2/invoke` still answers **405 with `Allow: POST`**, so nothing takes it for a call that worked.
  - A browser (`Accept: text/html`) gets a page in the site's shell: the curl line, the body
    `{product_id, capability_id, input}`, and links to the manifest, `/developers` and `/start`.
  - Everything else gets JSON: `error: method_not_allowed`, the same body and links.
- `GET /customers` answers 301 to `/`.
- POST on invoke is unchanged.
- Tests: `tests/test_invoke_get_help.py` (4).

## How it is rolled

Only `aimarket_hub/hub_routes/pages.py` and `aimarket_hub/__init__.py` change. Before the roll, on all six hubs, the
running copies of both files equal main's 3.26.4 files (`41336739…`, `a98089ed…`, checked 22 December ~17:55 UTC).
The rest of each image, including each hub's own home page variant (see `../hub-pages-en-2026-12-22`), stays as it is.

- `build.sh CONTAINER NEW_TAG`:
  - checks both running files against `expect.txt`;
  - builds one `COPY tree/ /` layer on the running image;
  - checks the new files, an unchanged `terminal-home.html` and `__version__` 3.26.5 inside the image.
- `indep.sh`: the same for Independent, on a copy of its venv (`hub-3264en-20261222` → `hub-3265-20261222`, drop-in
  with 26 z). In that venv, `aimarket_hub-3.26.4.dist-info` stays as it was; the hub reports `__version__`.
- `roll_hub.sh` / `roll_apex.sh` / `rollout_container.py` / `service_env.py`: the pages kit's (backup name `pre-3265`).

## Rollout

| Hub | UTC | Image / venv | Rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev (competing-lab `modelmarket-hub`) | 17:35:32 | `modelmarket-hub:3.26.5-20261222` | `modelmarket-hub-security-prev-1797960933178831728` | `modelmarket-hub-pre-3265-20261222T173532Z.db` 2.4M |
| hunt (`signal-hunt-hub-1`, PG) | 17:36:04 | `hub-3265-20261222:signal-hunt-hub-1` | `signal-hunt-hub-1-security-prev-1797960965852548503` | `signal-hunt-hub-1-pre-3265-20261222T173604Z.dump` 416K |
| uni (factory-vps `modelmarket-hub-uni`) | 17:36:59 | `hub-3265-20261222:modelmarket-hub-uni` | `modelmarket-hub-uni-security-prev-1797961022806207861` | `modelmarket-hub-uni-pre-3265-20261222T173659Z.db` 130M |
| hub.attestedmemory.net (`attested-memory-hub-hub-1`, PG) | 17:37:22 | `hub-3265-20261222:attested-memory-hub-hub-1` | `attested-memory-hub-hub-1-security-prev-1797961043890702484` | `attested-memory-hub-hub-1-pre-3265-20261222T173722Z.dump` 488K |
| independentai.network/hub (venv) | 17:37:50 | venv `hub-3265-20261222`, drop-in `zzzzzzzzzzzzzzzzzzzzzzzzzz-hub-3265-20261222.conf` (26 z) | `bash indep.sh rollback` (back to `hub-3264en-20261222`) | none |
| modelmarket.dev (factory-vps `modelmarket-hub`) | 17:38:36, right after a payout run, borrower themis only | `modelmarket-hub:3.26.5-20261222` | `modelmarket-hub-security-prev-1797961117818415040` | `modelmarket-hub-pre-3265-20261222T173836Z.db` 8.2M |

Times are the hosts' `date -u` (their wall clocks are CET or EST).

## Checks (17:40–17:45 UTC)

- Health 3.26.5 on all six. Restarts 0, no tracebacks in the first minutes. No PoolTimeout on attested; nothing
  `never released` on Independent. THEMIS is healthy.
- The payout run after the apex swap: 17:39:44 UTC, success.
- From outside, on each public address:
  - `GET /ai-market/v2/invoke` returns 405 with `Allow: POST` both as JSON and as HTML ("This address takes POST");
  - `POST {}` returns 422, as before;
  - `/customers` answers 301 to the hub's own `/`. Exceptions: hunt's public `/customers` stays 404, because its
    public site is the game and only API paths reach the hub; Independent's `/hub/customers` goes to
    `https://independentai.network/`.
- `verify_live.py` (ARD 1.0 client): six hubs OK, 42 checks each (uni 33). Independent is checked as
  `https://independentai.network/hub`.
- In every new image the home page hash equals the running one, so each hub kept its own home page variant.

## Seen, not changed

- On Independent the page's `/start` link, like the nav's on its other pages (`/hub/developers` already links
  `/start`), leads to the site root, where `/start` is 404. The hub's own page is `/hub/start` (200). This predates
  this release.
