# A real purchase with a refund on the new eSIM code, 26 December 2026

The owner: «давай проверим через аргус с возвратом». The owner topped up ARGUS's wallet, bought through ARGUS in Telegram and asked for the
refund. The assistant sent no payment; it read the results.

| What | Result |
|---|---|
| Offer | TR_0.5_7 from the private stand https://esim.modelmarket.dev/stand (`esim-test-rails`, image `esim-rails:prod-20261226-a828ea00e`) |
| Payment | 0.31 USDC from ARGUS to the seller, block 75454054, [0xea8050cd…](https://basescan.org/tx/0xea8050cd53cd4a9f0bb85fd26029aefa5d26f9596f9488b4c5f382a247ef5cbc) |
| Refund | 0.31 USDC back, block 75454156, [0xf275f745…](https://basescan.org/tx/0xf275f74566b531fd83a0f254e837e5395aa46e7e83a9761fefb24b057959a702), 20 seconds after the order settled |
| Stand's order file | one new order: `settled`, `refunded`, the same nonces and transactions as on chain |
| Supplier | the profile is cancelled, never installed, 0 bytes used; the wholesale balance is $20 before and after |
| Balances | ARGUS 0.34794 USDC before and after; the seller 0 before and after. The facilitator paid the gas |
| Code | the `src` files on the stand are byte for byte those in the 0.5.2 tarball |

`verify_chain.py` repeats the chain part: both receipts, amounts, addresses and nonces, and that ARGUS had one outgoing and one incoming
transfer around them. Two public nodes gave the same receipts; the transfer list came from one of them.

Not covered: the recovery paths for lost answers. Nothing was lost in this purchase, so those are proven by the tests only.

The hub did not count the two receipts (`no listing on this hub published the key`): the stand is private and in no hub, as intended.
