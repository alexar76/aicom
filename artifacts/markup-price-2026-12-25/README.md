# Does the price a shop gives to machines equal the price a person sees?

Measured on 25 December 2026, 04:30-04:45 UTC, from one address in the Netherlands. Question: is there a base for a signed
public log of "price for robots against price for people". **Answer: no. A wrong price is rare, about 1 shop in 100.**

| Step | Shops |
|---|---|
| Random product-like addresses, one per domain, from 499 random blocks of the Common Crawl index CC-MAIN-2026-51 | 1,635 |
| Shopify addresses that answered 429 at any pace (not measured) | 559 |
| Page readable, robots.txt allows it, price in JSON-LD | 449 |
| Price in the markup and a price on the page: compared | 407 |
| Same price | 396 |
| Same goods shown in another currency (three of them rial/toman, equal sums) | 6 |
| Markup holds the bulk price, one piece costs more | 1 |
| **Different price** (2: markup without VAT; 2: markup says 0, page shows a real price) | **4 = 1.0 % (95 %: 0.4-2.5)** |

Of the 36 pages that show no price at all, 16 say `price: 0` in the markup (3.6 % of 443, 95 %: 2.2-5.8): "price on request"
reads as "free" to a program. 6 of the 449 pages could not be measured.

## Method
`sample.py` draws the addresses, `pre.py` checks robots.txt and the markup, `measure.cjs` opens the page once in Chromium and
compares the JSON-LD of the HTML the server sent with the text visible in that same load. `check.cjs`: 18 pages with a known
answer, all right. Cryptorefills (known gap: $2.89 against $6.36) is flagged by the same code; it is a control, not in the counts.
All 33 automatic mismatches were read by hand, 13 of them with pictures. 40 random matches were read as a list.

## What this does not show
- Shopify, a third of the sample; large marketplaces, which are rare in a random draw by domain.
- Fees that appear only at checkout, and shops that serve a robot another page than a person (we came as a robot only).
- Quality of the prices chat-bots quote. They may be wrong for reasons other than the markup.
