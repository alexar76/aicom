# Pay for an eSIM with USDT: rollout record

Live since 24 December 2026, about 20:55 UTC: https://modelmarket.dev/services/esim/pay-with-usdt (also /ru /es /fr /zh).

- **What it does.** Adds one USDT transfer to the plan price and compares six shops for 38 countries. The page carries its data.
- **Code.** `services/guides/usdt_data.py` (reads shops and networks), `usdt.py` (page), `usdt.js`, `usdt.css`, `test_usdt.py`,
  `usdt.test.cjs` (6,384 sums in the browser equal `usdt.py`).
- **Refresh.** factory-vps `mm-guide-usdt.timer`, 02:25 and 14:25 UTC, account `mm-guide-prices`, about 75 s. A shop or a
  network that cannot be read keeps its last value and date. Code goes there with `install_prices.sh`.
- **Rollback.** `/root/mm-portal-usdt-99d11a0ee/prev` (nginx snippet, changed pages, funnel.py), generator
  `/root/mm-guide-prices-prev-20261224-205224`; stop with `systemctl disable --now mm-guide-usdt.timer`.

## Measured on 24 December 2026
- TRON: 342 USDT transfers in 8 blocks. 90 used about 130,000 energy (the recipient had never held USDT). 54 senders burned
  TRX for all the energy: 6.4 or 13.0 TRX. The page adds bandwidth: 6.8 and 13.4 TRX, $1.94 and $3.83.
- Ethereum moved between $0.03 and $0.14 within one evening. BNB Chain, Arbitrum, Polygon and Solana: under one cent (median).
- Cryptorefills, Turkey, 5 GB / 30 days: $2.89 in the page's schema.org markup, $6.36 on the buy button. We use the button.

## Rules kept
- robots.txt read first. Cypher's `/api/` is closed to crawlers, so its public MCP server is used. Bitrefill answers scripts
  with 403: named on the page, not read. CryptoeSIM shows part of its list only: named, not compared.
- No purchase was made at any of the shops, and the page says so. No affiliate links to them.
- Also rolled: `funnel.py` (the host's copy lacked the carrier-pilot labels that main had) and the podcast page's structured data.
