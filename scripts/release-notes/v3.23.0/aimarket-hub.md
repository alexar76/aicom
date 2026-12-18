# AIMarket Hub 3.23.0 — a delivery is bound to the payment that bought it

```bash
pip install aimarket-hub==3.23.0
```

The last GitHub release was v3.22.8. PyPI also has 3.22.9; both are described here.

**3.23.0: receipt binding version 2 (spec §7.3.9).** The binding signed the request, the answer, the receipt and an
optional buyer nonce, and not the order. Two orders for the same input with the same answer got bindings that
differed only in the receipt nonce and the time, both chosen by the hub, so a delivery made for one order verified
for the other unless the buyer had sent a fresh `X-Client-Nonce`. The failure class was described in
x402-foundation/x402#2833 on 14 December 2026.

- A call the buyer paid over x402 carries a version 2 binding. It also signs `payment`: `scheme` (`x402`), `network`
  (CAIP-2), `payer` and `nonce`, the EIP-3009 authorization nonce of the hub's 402 for that call. The signed bytes
  are `receipt_binding:2|` and the SHA-256 hex of the ten fields. `v` is bound, so a version 2 binding cannot be
  passed off as version 1 with the payment removed.
- `POST /ai-market/v2/receipts/verify` accepts `payment_nonce` and reports `payment_matches`. A version 1 binding
  checked against a payment nonce does not match.
- Only the buyer's own payment is bound. A payment the hub makes to a peer from its bridge wallet is not.
- A binding with no payment is version 1, byte for byte: calls paid from credits, a channel or an escrow
  authorization keep it. A buyer of a routed call paid from credits still needs `X-Client-Nonce` to tie it to an
  order.
- New normative vector: `aimarket-protocol/test-vectors/receipt-binding-payment-signed.json`. The version 1 vector
  is unchanged.

**3.22.9.**

- **A service that is not a hub learns what to do.** The card of an unapproved hub adds a line when the well-known
  document is missing: `aimarket node` serves these documents next to an existing API. When the assay cannot fetch
  a document, its text names the URL the hub asked for.
- **`aimarket doctor`** in local mode keeps the response headers, so an x402 V2 402, which carries its offer only in
  the `PAYMENT-REQUIRED` header, is no longer read as a 402 with no payment instructions.
- **Buyers see the provider's error code again.** The hub does not forward a provider's error body, because its
  text may describe a private service. It now passes on the code alone, and only when it looks like one, for example
  `Provider returned 402 (allowance_required)`.

Details: `docs/release-3.23.0.md` and `docs/release-3.22.9.md` in this repository.
