"""What the listing promises to return, stated and signed on the 402, before the buyer pays.

The offer of the x402 Offer and Receipt extension (``x402_offer_receipt``) signs the price, the payee and
the resource. It has no field for what will be delivered, so a buyer who checks an answer against a schema can show
which terms *it* fixed, not that the seller had published them (x402-foundation/x402#2833, 30 December 2026). The
catalogue does carry each listing's ``output_schema`` under the manifest signature, but nothing on the 402 said so.

A 402 for a listing with a published output schema therefore also carries, in its JSON body:

* ``accepts[].outputSchema``: the schema itself (x402 V1's own field, ``null`` until now), up to ``MAX_SCHEMA_BYTES``;
* ``extensions["aimarket-output-terms"].info.terms``: a JWS by the hub's signer over the capability, the SHA-256 of
  the schema's RFC 8785 bytes, the payment nonce of this 402, the hub whose catalogue wrote the schema, and the time.

The payment nonce joins it to the money: the buyer signs that nonce into the transfer, and the receipt binding names it
beside ``output_sha256``. So terms, payment and answer are one chain a third party can follow offline.

What it does not say: that the answer will match, or that it was checked. For a federated listing the hub states which
schema that peer's catalogue carried (``sourceHub``); it does not speak for the peer.

The JSON body only, never the PAYMENT-REQUIRED header: a proxy with the usual 4 KB header buffer answers 502 to a
larger one, and the header already takes 2.5 KB. The external offer payload stays exactly as its specification has it.
"""
from __future__ import annotations

import os
import time
from typing import Any

from aimarket_hub import rfc8785, x402_offer_receipt
from aimarket_hub.receipt_binding import CANONICALIZATION, jcs_sha256

EXTENSION = "aimarket-output-terms"
PAYLOAD_TYPE = "aimarket-output-terms"
PAYLOAD_VERSION = 1
MAX_SCHEMA_BYTES = 16 * 1024

_TERMS_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {"terms": {
        "type": "object",
        "properties": {
            "format": {"type": "string", "const": "jws"},
            "signature": {"type": "string", "description": "JWS compact serialization containing the output terms"},
        },
        "required": ["format", "signature"],
    }},
    "required": ["terms"],
}


def enabled() -> bool:
    """On unless AIMARKET_X402_OUTPUT_TERMS is 0/false/off: a client that does not know the extension ignores it."""
    return os.environ.get("AIMARKET_X402_OUTPUT_TERMS", "1").strip().lower() not in {"0", "false", "off", "no"}


def for_listing(signer: Any, cap: Any, *, resource_url: str, payment_nonce: str, hub_url: str,
                now: int | None = None) -> tuple[dict[str, Any], dict[str, Any] | None] | None:
    """``(extension, schema)`` for a listing with a published output schema, else None.

    ``schema`` is None when it is longer than ``MAX_SCHEMA_BYTES``: the digest still stands, and the catalogue has the
    schema. A schema outside I-JSON has no RFC 8785 bytes, so nothing is stated about it."""
    schema = getattr(cap, "output_schema", None)
    if not isinstance(schema, dict) or not schema or not payment_nonce:
        return None
    try:
        size = len(rfc8785.canonicalize(schema))
        digest = jcs_sha256(schema)
    except rfc8785.NotIJson:
        return None
    issued = int(now if now is not None else time.time())
    source = str(getattr(cap, "source_hub", "") or "local")
    payload = {
        "type": PAYLOAD_TYPE,
        "version": PAYLOAD_VERSION,
        "resourceUrl": resource_url,
        "productId": str(getattr(cap, "product_id", "") or ""),
        "capabilityId": str(getattr(cap, "capability_id", "") or ""),
        "sourceHub": hub_url if source == "local" else source,
        "outputSchemaSha256": digest,
        "canonicalization": CANONICALIZATION,
        "paymentNonce": payment_nonce.lower(),
        "issuedAt": issued,
        "validUntil": issued + x402_offer_receipt.offer_ttl_s(),
    }
    extension = {EXTENSION: {
        "info": {"terms": {"format": "jws", "signature": x402_offer_receipt.jws_sign(signer, payload)}},
        "schema": _TERMS_SCHEMA,
    }}
    return extension, (schema if size <= MAX_SCHEMA_BYTES else None)


def verify(token: str, public_key: bytes, *, output_schema: Any = None,
           payment_nonce: str | None = None) -> dict[str, Any]:
    """Check signed output terms against a key the CALLER trusts and, when given, that they are about this schema and
    this payment. Each check is reported on its own; ``valid`` is all of them."""
    payload = x402_offer_receipt.jws_verify(token, public_key)
    # A hub signs offers and receipts with the same key: a token of another kind is not output terms.
    ours = (payload is not None and payload.get("type") == PAYLOAD_TYPE
            and type(payload.get("version")) is int and payload["version"] == PAYLOAD_VERSION
            and payload.get("canonicalization") == CANONICALIZATION)
    report: dict[str, Any] = {"signature_valid": ours}
    if output_schema is not None:
        try:
            report["schema_matches"] = ours and payload.get("outputSchemaSha256") == jcs_sha256(output_schema)
        except rfc8785.NotIJson:
            report["schema_matches"] = False
    if payment_nonce is not None:
        report["payment_matches"] = ours and payload.get("paymentNonce") == payment_nonce.strip().lower()
    report["valid"] = all(report.values())
    report["terms"] = payload if ours else None
    return report
