# eSIM node, storefront and the credit top-up: the money fixes are live · 26 December 2026 UTC

Owner: «Выкатить eSIM», then «проверяй потом все вливай в мэйн и на прод». The fixes are those of `25659efb9`. All on factory-vps.

| What | Before | After | Time |
|---|---|---|---|
| `esim-node` (modelmarket.dev/providers/esim) | image `c93ca81c089e` | `esim-rails:prod-20261226-a828ea00e` | 05:40 |
| `travel-esim` (esim-shop.modelmarket.dev, the /kit guides) | `travel-esim:esim24-links-20261220` | `travel-esim:prod-20261226-a828ea00e` | 05:42 |
| `/usr/local/sbin/okx-a2mcp-credit-topup` | sha256 `28f7dc7d…` | `c7077875…`, equal to main | 05:41 |

Both services are demos: live prices, payments off. The fixes in how money moves do not act there until a selling window is opened.
The top-up script does act: it grants the gateway credit every hour when the balance is under $1.

## How

- Every running file was compared with main's history: all of them were older versions of files in main, none held a change of its own.
  The rollout therefore also brought what was in main and not running since October to 20 December (the guides, the request-bound signature
  helper, the x402 packages, Node 22.23.4 in the storefront).
- `rails/deploy.sh` and `store/deploy.sh` from a clean tree at `a828ea00e`: build on the host, swap, health check, automatic rollback.
  Settings, volumes, ports and networks as they were.
- The script's own test ran on the host with a stand-in `docker` (six cases), then the file was replaced and the service run once.

## Checked

- Node: `listing.json` byte for byte as before, the same key, 1,884 offers in 204 countries; `esim-rails check` passes (a demo node has no
  x402 terms to show). `esim-federation` reaches it; the price history timer ran after the swap.
- Storefront: 15 addresses answer as before (`pages-before-after.txt`); only the guides and `store.js` changed size. The plan filter works
  in a browser. An order is refused with `demo_mode`.
- Top-up: "balance $2.637 >= $1: nothing to do", exit 0. No grant was made.

## The private stand, 08:18-08:19 (owner: «Обновить стенд»)

`esim-test-rails` and `esim-test-store` are the only pair with payments on. nginx lets only ARGUS's host reach the node; the store
listens on loopback only. Both were recreated on the two images above with `rollout_container.py`: same settings, volumes and ports.
No order was open: every paid one was already refunded.

- Node: the same `listing.json` and key, payments on, refunds automatic, the order file unchanged. From ARGUS's host an unpaid order
  gets 402 with 0.31 USDC on Base, an unknown offer and a changed quote token get 400, and an authorization valid for a year is refused
  with `authorization_too_long`. Everyone else still gets 403.
- Store: the pages answer; two unpaid orders (USDC by signature, USDC by transfer) were created to see the payment terms. They expire
  by themselves.
- No real payment was made during the rollout. The owner made one at 10:33 UTC, with a refund: `artifacts/esim-live-purchase-2026-12-26/`.

## Not done

`@aimarket/esim-rails` 0.5.2 is not on npm, and the GitHub mirror is not synced.

## Rollback

`esim-node-prev` and `travel-esim-prev` are kept stopped: stop and rename the new container, rename the old one back, start it.
The script: `/root/okx-topup-20261226/okx-a2mcp-credit-topup.before`. The order files did not change.
The stand: `esim-test-rails-security-prev-1798273078632911676` and `esim-test-store-security-prev-1798273145209229464`; its data before the
swap is in `/root/esim-stand-20261226/data-before`.
