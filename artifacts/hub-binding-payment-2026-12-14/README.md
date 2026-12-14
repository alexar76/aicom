# Hub 3.23.0: the receipt binding names the buyer's x402 payment (2026-12-14)

On 2026-12-14 viftode4 described a failure class in x402-foundation/x402#2833: a correct delivery from an earlier
order is shown for a second order after the first transfer failed or was consumed. Content, batch, path and parties
are identical, so a content check passes and only the order binding differs. Our hubs had both halves of that gap,
checked in `aimarket_hub/receipt_binding.py`:

1. The buyer's nonce (`X-Client-Nonce`) is optional. Without it, `client_nonce` is bound as `null`. Two orders for
   the same input with the same answer then get bindings that differ only in `receipt_nonce` and `timestamp`, which
   the hub chooses.
2. The x402 payment was not among the bound fields. The binding tied a delivery to a call, not to the payment that
   bought it.

Owner, 2026-12-14: «давай закроем дыры а потом напишем ответ», then «да, выкатывай».

## Change (main aa611524c, cherry-picked as eac654330)

- A call the buyer paid over x402 gets a version 2 binding. It also signs `payment`: `scheme` (`x402`), `network`
  (CAIP-2), `payer` and `nonce`, the EIP-3009 authorization nonce of the hub's 402 for that call. That nonce is
  issued per order and opened only by the 402's payment secret. The bytes are `receipt_binding:2|` and the SHA-256
  hex of the ten fields. `v` is bound, so the binding cannot pass as version 1 with the payment removed. This closes
  gap 2, and gap 1 for x402-paid calls: they are tied to their order without `X-Client-Nonce`.
- `POST /ai-market/v2/receipts/verify` takes `payment_nonce` and reports `payment_matches`. A version 1 binding
  checked against a payment nonce does not match.
- Only the buyer's own payment is bound. A payment the hub makes to a peer from its bridge wallet is not.
- A binding with no payment stays version 1, byte for byte. The outside implementation of the protocol and every
  existing verifier keep working.
- **What is still open (gap 1, credits).** On a local call paid from credits, the receipt nonce is the ledger hold.
  On the escrow rail it is the `receiptId` the buyer signed. A routed call paid from credits binds the provider's
  receipt, not the routing hub's hold, so its buyer still needs `X-Client-Nonce`. This is stated in spec §7.3.9 and
  in the receipts guide (five languages). Unpaid calls have no order to substitute.
- The change also covers: spec §7.3.9, the new vector `aimarket-protocol/test-vectors/receipt-binding-payment-signed.json`
  (the v1 vector is unchanged), `aimarket-hub/docs/release-3.23.0.md`, and the version 3.23.0 (pyproject, `__init__`,
  server.json, uv.lock).

Tests: `tests/test_receipt_binding.py` 20 passed. The new tests cover:

- two orders with the same content: order 1's binding is refused for order 2's nonce;
- relabelling v2 as v1;
- every payment field signed;
- a federated call paid over x402 end to end, with the 402, the fake chain and `/receipts/verify`;
- the v2 vector.

The whole hub suite: 4,545 passed, 70 skipped, 0 failed.

## Rollout, 2026-12-14 07:10–07:13 UTC

Open alerts read first: disks of the backup receiver, oracle, competing-lab (91 %, 8.8 GB free) and pingblip;
nothing on the hubs.

Every hub on 3.22.9 ran the seven touched files with exactly main's hashes (checked in each container and venv), so
the kit `kit/` overlays the seven files FROM each running image. `build.sh` checked the running hashes and that no
container holds files its image lacks. `hub/smoke.py` passed in each new image and failed in each running one
(`AssertionError: 3.22.9`). Server folder on each host: `/root/hub-binding-payment-20261214`.

| hub | host, unit | switched (UTC) | new | rollback | DB copy |
|---|---|---|---|---|---|
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 07:10:56 | `hub-3230-bindpay-20261214:signal-hunt-hub-1` (`d60fc2ed…`) | image `d75b4145…` (`hub-3229-20261213:signal-hunt-hub-1`), container `signal-hunt-hub-1-security-prev-1797232257711769853` (kept without its Compose labels) | `/root/hub-backups/signal-hunt-hub-1-pre-bindpay-20261214T071056Z.dump` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 07:11:37 | `hub-3230-bindpay-20261214:modelmarket-hub-uni` (`4f37450d…`) | image `883b81ab…`, container `modelmarket-hub-uni-security-prev-1797232300615462036` | `/root/hub-backups/modelmarket-hub-uni-pre-bindpay-20261214T071137Z.db` |
| modelmarket.dev | factory-vps `modelmarket-hub` (+ THEMIS) | 07:12:40, right after a payout run; only `themis` borrowed the namespace | `hub-3230-bindpay-20261214:modelmarket-hub` (`54c95b4a…`) | image `caf4b90c…`, container `modelmarket-hub-security-prev-1797232361281328542` | `/root/hub-backups/modelmarket-hub-pre-bindpay-20261214T071240Z.db` |
| independentai.network/hub | indep `independentai-hub.service` | 07:13:15 | venv `/opt/independentai/venvs/hub-3230-bindpay-20261214`, drop-in `zzzzzzzzzz-hub3230-bindpay-20261214.conf` | `./indep_bindpay.sh rollback` (venv `hub-3229-d6371264a-20261213`) | none (Postgres; no migration) |

Checks after each switch:

- health reports 3.23.0 on the public URL;
- healthy, 0 restarts, no traceback;
- on the apex: well-known, manifest and federation peers 200, THEMIS 200, the payout unit not failed, the files'
  hashes equal `expect.txt`;
- on Independent: the venvs differ in exactly the seven files; the smoke failed on the old venv and passed on the new.

No paid x402 call was made to see a live version 2 binding: that would move money. The end-to-end test covers it.

**Canary and Attested, the same day.** Both still ran 3.22.0 at first. Their `invoke.py`, `local_admission.py`,
`federated_admission.py` and `__init__.py` differed from main, so they were left out of the first switch. Owner:
«обнови канари и attested до 3.22.9» (`../hub-3229-canary-attested-2026-12-14/`), then «Да, выкатывай».

The overlay then went on their 3.22.9 images with the same kit. `build.sh` matched the seven running files to
`expect.txt`. The smoke passed in the new images and failed in the running ones.

| hub | switched (UTC) | new | rollback | DB copy |
|---|---|---|---|---|
| hub.modelmarket.dev | 07:39:16 | `hub-3230-bindpay-20261214:modelmarket-hub` (`c0bf3caa…`) | image `7128c773…` (`hub-3229-20261214:modelmarket-hub`), container `modelmarket-hub-security-prev-1797233957363748604` | `/root/hub-backups/modelmarket-hub-pre-bindpay-20261214T073916Z.db` |
| hub.attestedmemory.net | 07:39:26 | `hub-3230-bindpay-20261214:attested-memory-hub-hub-1` (`8aa373af…`) | image `e9121551…` (`hub-3229-20261214:attested-memory-hub-hub-1`), container `attested-memory-hub-hub-1-security-prev-1797233967097466650` | `/root/hub-backups/attested-memory-hub-hub-1-pre-bindpay-20261214T073926Z.dump` |

Checks after the switch, on both hubs:

- health reports 3.23.0;
- health, well-known, manifest and federation peers return 200 on the public URL;
- the container is healthy, with 0 restarts and no traceback.

All six hubs report 3.23.0.

## Rollback

- **Apex:** after a payout run, as `roll_apex.sh` waits for, run
  `cd /root/hub-binding-payment-20261214 && bash roll_hub.sh modelmarket-hub sha256:caf4b90c339d63e89de6b0391e897f0b65bc34659d231b39652688fa43125c98 http://127.0.0.1:9083/ai-market/v2/health,http://127.0.0.1:9460/health`
  (or use the tag `hub-3229-20261213:modelmarket-hub`).
- **uni:** the same script with `modelmarket-hub-uni`, `hub-3229-20261213:modelmarket-hub-uni` and `127.0.0.1:9183`.
- **hunt:** the same script with `signal-hunt-hub-1`, `hub-3229-20261213:signal-hunt-hub-1`, `127.0.0.1:9084` and
  `signal-hunt-postgres-1`.
- **Independent:** `cd /root/hub-binding-payment-20261214 && ./indep_bindpay.sh rollback`.
- **Canary, Attested:** run the same `roll_hub.sh` with the previous image of the table above. Use the canary on port
  9083. Use Attested on port 9084 with `attested-memory-hub-postgres-1`.
- **Code:** revert aa611524c. A hub that rolls back stops issuing version 2 bindings. Version 2 bindings it already
  issued keep verifying only on a 3.23.0 hub.
