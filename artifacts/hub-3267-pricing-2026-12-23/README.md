# Hub 3.26.7: prices and limits on one page, API document without pages and files · 23 December 2026 UTC

Owner: «Что стоит сделать - сделай» (three points from the evening's outside-signals pass).

## Why

APIs.io (API Evangelist) wrote about HISTOR's data on 21 December and rated modelmarket.dev 27.8 of 100. Two of its
reasons were true of our side: no page says what access costs and on what terms, and the API catalogue built from
our documents listed a site icon and stylesheets as APIs.

## What changed

- `/pricing` (`aimarket_hub/pricing_page.py`), five languages: free calls, price range, x402 prices, ways to pay,
  limits. It types no number of its own: trial terms, key credit, top-up limits, prices and routes come from the
  functions the manifest and the limiters use, so each hub shows its own terms. The per-network cap on free calls
  stays unpublished, as in the manifest. Linked from every page's footer and from modelmarket.dev's home page.
- `/openapi.json` no longer lists pages, stylesheets, scripts, translation files and client downloads. They are
  served as before. ATLAS had the icon: `/`, `/embed` and `/favicon.svg` left its document too.
- `docs/receipts*.md`: the independent check of the receipt binding (viftode4) and the x402 receipt format matrix.
- `modelmarket.dev/.well-known/security.txt` (nginx, `deploy/nginx/static/modelmarket-root/security.txt`). It expires
  on 1 December 2027; `tests/test_security_txt.py` fails 30 days before.
- HISTOR `/datasets/cite/#works`: the APIs.io article. The x402 matrix is not there: it is about the hub's receipts, not
  about HISTOR's data.

Not done: `/terms` and `/privacy` (legal text, the owner's to approve), `/status`, `/changelog`.

## How it is rolled

`sync_tree.sh` fills `tree/` and `expect.txt`; `build.sh CONTAINER TAG [apex]` adds one `COPY` layer to the running image
after checking that the running files are 3.26.6's; `roll_hub.sh` / `roll_apex.sh` swap the container; `indep.sh` does the
same with a copy of Independent's venv (drop-in with 28 z).

## Tests

The whole hub suite ran in a gVisor container on competing-lab (the Mac was busy with another session's rendering).

- First run, four parts: clean up to `test_p*`, except five tests that need the `acex` package, which the container did
  not have. After that the container's 2 GB of temporary space was full and the other files failed on it (411 failures and errors, the five included).
- Second run of every file from `test_p*` on, temporary files removed after each test: 1,770 passed, 66 skipped, 2 failed.
- The two: `test_widget_stays_embeddable` (needs the sibling `aimarket-widget`) and
  `test_lost_success_is_recovered_without_rpc` (0.1 s timeouts, failed the same way on 22 December). Both pass on the
  Mac, and so do the `acex` ones.
- New: 16 tests in `tests/test_pricing_page.py`.

## Rollout, 23 December 2026 UTC

| Hub | Switched | Live check (`verify_pricing.py`) |
| --- | --- | --- |
| hub.modelmarket.dev | 20:43 | 31 of 31 |
| hunt.modelmarket.dev | 20:44 | 31 of 31, on its host |
| uni.modelmarket.dev | 20:44 | 36 of 36 |
| hub.attestedmemory.net | 20:44 | 36 of 36 |
| independentai.network/hub | 20:44 | 36 of 36 |
| modelmarket.dev | 20:46 | 36 of 36 |

Two hubs have fewer checks because they offer fewer terms to compare. After the roll: no restarts, no tracebacks in the
logs, the AID endpoint proof of modelmarket.dev/mcp verifies. ATLAS was switched at 20:26.

- hunt.modelmarket.dev shows only its API to the outside, so its page is not public (neither are `/start` and `/hubs`).
- Independent's nginx passes root paths by a list. `pricing` was added to it in
  `/etc/nginx/sites-enabled/independentai.network` on its host; the file before is
  `/root/independentai.network.before-pricing-20261223`. The site file has no copy in this repository.
- Rollback: the previous containers are kept as `*-security-prev-*`; Independent: `bash indep.sh rollback`.
