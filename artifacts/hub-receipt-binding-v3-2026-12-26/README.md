# Receipt binding version 3 · prepared 26 December 2026, live since 15:55 UTC that day

Owner, 26 December: «Да, подготовь», after a comment in x402-foundation/x402#2833 (VoiceScapee, 14:33 UTC) that
was not addressed to us. Nothing was posted there. Rolled out the same day as hub 3.27.0 on seven hubs (owner:
«Да, выкатывай»), and made the default form on all of them at 16:15 UTC («Да, по умолчанию»); record and live checks:
`artifacts/hub-3270-2026-12-26/README.md`. "Asked for, not default", "To roll out" and "Not done" below describe the
state before that.

## Why

The thread moved to two things a delivery receipt should say by itself, and announced that receipts would be graded
on them in January: which bytes the digest covers, and which media type was promised. Our `receipt_binding`
(spec §7.3.9, versions 1 and 2) against that:

| Question | Versions 1 and 2 | Version 3 |
|---|---|---|
| Is the output digest signed and tied to the payment? | yes (checked by viftode4 and nutstrut on the receipt of 14 December) | yes |
| Does the binding say which bytes were hashed? | no; the rule is only in the spec | `canonicalization: "rfc8785"` |
| Can a client in another language recompute the digest? | no: numbers are spelled the Python way (`21.0`, `1e-07`) | yes: RFC 8785 from the parsed answer |
| Does the binding name a media type? | no | `output_media_type: "application/json"` |

The second and third rows were a known debt: the spec said "a later binding version may move both digests to
RFC 8785".

## What version 3 is

Twelve signed fields: the nine of version 1, `canonicalization`, `output_media_type`, and `payment`, which is always
present and `null` when the buyer did not pay over x402. Both digests and the signed bytes
(`receipt_binding:3|…`) are SHA-256 over RFC 8785 bytes.

Decisions, and what they cost:

- **Asked for, not default.** A buyer sends `X-Receipt-Binding-Version: 3`; without it the hub answers as before, so
  the two outside checkers written against versions 1 and 2 keep working. An operator makes it the default with
  `AIMARKET_RECEIPT_BINDING_VERSION=3`. Cost: someone who grades our hub without the header still sees version 1 or 2.
  Making it the default is one setting and the owner's decision.
- **An unknown header value is ignored, not refused.** A refusal would be kept as the answer of the request's
  `Idempotency-Key`, and a hub older than the header ignores it too.
- **A value RFC 8785 cannot carry gets the earlier form.** An integer beyond ±(2^53 − 1) is another number after a
  JavaScript client has parsed it; the hub issues version 1 or 2 for such an answer and the buyer sees it in `v`.
- **The digest is of a JSON value, not of the bytes on the wire.** The binding travels inside the body it describes,
  so it cannot hash that body. The spec and the guide say so in plain words, and that a match proves which value was
  signed, not that the answer was good.
- **The media type check is honest about its reach.** An answer that is not JSON carries no binding the buyer could
  read, so "JSON promised, HTML delivered" cannot be caught from inside the answer. The check serves a verifier that
  holds the binding and the observed `Content-Type` as stored evidence: essence decides, a difference in parameters
  only is reported apart and does not fail, nothing observed is no row.
- **A full RFC 8785 serializer in the hub** (`aimarket_hub/rfc8785.py`). The ecosystem's canonicalizer (`awr.jcs`)
  refuses fractions on purpose, which is right for our own documents and impossible for a capability's answer.

## Files

| File | What |
|---|---|
| `aimarket-hub/aimarket_hub/rfc8785.py` | RFC 8785 bytes with ECMAScript number serialization; refuses values outside I-JSON |
| `aimarket-hub/aimarket_hub/receipt_binding.py` | version 3 build and verify, the header, the setting, the media type check |
| `aimarket-hub/aimarket_hub/hub_routes/invoke.py`, `verification.py`, `api_models.py`, `api.py` | the invoke route passes the wish, `/receipts/verify` takes `content_type`, CORS allows the header |
| `aimarket-hub/tests/test_rfc8785.py`, `tests/test_receipt_binding.py` | tests |
| `aimarket-protocol/spec.md` §7.3.9 | the normative text |
| `aimarket-protocol/test-vectors/receipt-binding-v3-signed.json`, `generate_binding_v3.py`, `verify_binding_v3.mjs` | the vector, its generator with its own canonicalizer, and a Node-only verifier |
| `aimarket-hub/docs/receipts.md` and four translations, `README.md` and four translations | the guide and the setting |

## Checked

- **Numbers against V8.** `es_number` against Node's `String(number)` on 1,015,026 doubles (a million random bit
  patterns and the neighbourhoods of the layout borders 1e21, 1e-6, 1e-7, 2^53 and others): 0 differences. The test
  suite repeats this on about 20,500 values when Node is present.
- **The RFC's own samples.** All 26 rows of RFC 8785 Appendix B (copied from the RFC text fetched on 26 December),
  the serialization example of section 3.2.2 and the sorting example of section 3.2.3.
- **Another language.** `verify_binding_v3.mjs` recomputes both digests, the signed bytes and both Ed25519
  signatures of the vector with Node alone: 18 checks pass. The Node snippet printed in the guide was run on the
  vector as printed.
- **Three implementations agree** on the vector: the hub's, the generator's own canonicalizer, and Node.
- **The hub end to end** (test client): a request with the header gets version 3 with digests equal to what
  `JSON.stringify` over sorted keys gives for the parsed body, while the same answer on the wire reads `21.0` and
  `1e-07`; `/receipts/verify` confirms it with the `Content-Type` the answer came with and refuses it for `text/html`;
  a request without the header gets version 1 as before.
- **Refusals.** A version 3 binding relabelled as 1, 2, `3.0`, `true` or `"3"` does not verify; a forged binding with
  a field outside I-JSON is reported invalid without an error; a `canonicalization` the code does not know leaves the
  digests unmatched even under a valid signature.

Test counts are in the commit message.

## To roll out

With the next hub release, as an ordinary code roll of the files above (seven hubs: the six and MOMUS's copy on
admin-vps). No setting is needed for the header to work. After the roll, check on a live hub:

```bash
curl -s https://modelmarket.dev/ai-market/v2/invoke -H 'Content-Type: application/json' -H 'X-Receipt-Binding-Version: 3' -d '{"product_id":"…","capability_id":"…","input":{…}}' -o answer.json
```

then `node verify_binding_v3.mjs`-style recomputation of `input_sha256` and `output_sha256` from `answer.json`.
`AIMARKET_RECEIPT_BINDING_VERSION=3` on a hub makes version 3 its default; that is a separate decision.

## Not done

- No hub runs this. The hub version (3.26.9 in main) was not changed: the release that carries it names it.
- The MCP door (`/mcp` tools) has no way to ask for version 3 per call; it follows the hub's default.
- `aimarket-protocol` and `aimarket-hub` mirrors on GitHub get this with their next sync by the colleague.
- An escrow answer resumed after an interrupted capture and A2A task artifacts still carry no binding of any version.
