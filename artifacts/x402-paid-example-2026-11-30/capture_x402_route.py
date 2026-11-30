"""One paid call to https://modelmarket.dev/x402/histor-check, the way a stock x402 client pays.

Checks the signed offer on the 402 and the signed receipt on the paid answer (x402 Offer and
Receipt extension, live on these routes since 2026-11-30 12:21 UTC) against the key that
/.well-known/x402 publishes as `offerReceipt`. Saves the exchange into ./capture-x402-<UTC time>/.

The wallet owner runs it, from the repository root:

    uv run --project aimarket-hub python artifacts/x402-paid-example-2026-11-30/capture_x402_route.py --pay

Signs one EIP-3009 authorization for exactly 1000 USDC units ($0.001) on Base from index 1 of
~/.aicom-base-deployer-v4.json to 0x1218...Ad0a and sends it as PAYMENT-SIGNATURE; the seller's
facilitator submits it, so the wallet needs no ETH. The route settles only when it answers
below 400. Refuses any other price, recipient or token before anything is signed. Prints no key
or mnemonic. Without --pay it reads no key.
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import secrets
import sys
import time
import urllib.error
import urllib.request

from aimarket_hub import x402_offer_receipt as oar

ORIGIN = "https://modelmarket.dev"
URL = ORIGIN + "/x402/histor-check"
BODY = {"endpoint": "https://mcp.redu.cloud/mcp"}
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
PAY_TO = "0x1218ff36C5d2e3B6A565CdB1A8B1AcCFc606Ad0a"
PRICE_UNITS = 1000
KEYFILE = pathlib.Path.home() / ".aicom-base-deployer-v4.json"


def http(method: str, url: str, body: dict | None = None, headers: dict[str, str] | None = None):
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"content-type": "application/json",
                                              "user-agent": "aimarket-x402-example/1", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=120) as answer:
            return answer.status, dict(answer.headers.items()), answer.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()


def header(headers: dict[str, str], *names: str) -> str:
    wanted = {name.lower() for name in names}
    return next((value for key, value in headers.items() if key.lower() in wanted), "")


def save(folder: pathlib.Path, name: str, status: int, headers: dict[str, str], body: bytes) -> None:
    (folder / f"{name}.headers.json").write_text(json.dumps({"status": status, "headers": headers}, indent=1))
    (folder / f"{name}.body").write_bytes(body)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pay", action="store_true", help="sign and send the payment ($0.001 USDC)")
    args = parser.parse_args()
    folder = pathlib.Path(time.strftime("capture-x402-%Y%m%dT%H%M%SZ", time.gmtime()))
    folder.mkdir()

    _, _, raw = http("GET", ORIGIN + "/.well-known/x402")
    (folder / "well-known-x402.json").write_bytes(raw)
    published = json.loads(raw)["offerReceipt"]
    key = base64.b64decode(published["publicKey"])
    checks: dict[str, object] = {"published_kid": published["kid"],
                                 "published_key_is_the_kid": oar.did_key_url(key) == published["kid"]}

    status, headers, body = http("POST", URL, BODY)
    save(folder, "1-unpaid", status, headers, body)
    if status != 402:
        print(f"expected 402, got {status}; nothing paid")
        return 1
    required = json.loads(base64.b64decode(header(headers, "payment-required")))
    accept = required["accepts"][0]
    offer_jws = required["extensions"][oar.EXTENSION]["info"]["offers"][0]["signature"]
    (folder / "1-offer.jws").write_text(offer_jws)
    offer = oar.jws_verify(offer_jws, key)
    checks.update({"offer_verifies_under_published_key": offer is not None, "offer_payload": offer})
    print("signed offer:", json.dumps(offer))
    terms = (offer is not None and offer["payTo"].lower(), offer is not None and offer["amount"],
             accept.get("scheme"), accept.get("network"), str(accept.get("asset", "")).lower(),
             str(accept.get("payTo", "")).lower(), str(accept.get("amount")))
    wanted = (PAY_TO.lower(), str(PRICE_UNITS), "exact", "eip155:8453", USDC.lower(), PAY_TO.lower(), str(PRICE_UNITS))
    if not checks["published_key_is_the_kid"] or terms != wanted:
        print(f"unexpected terms, nothing signed: {terms}")
        return 1
    if not args.pay:
        (folder / "checks.json").write_text(json.dumps(checks, indent=1))
        print(f"no --pay: stopped before reading any key. Files in {folder}/")
        return 0

    from eth_account import Account

    Account.enable_unaudited_hdwallet_features()
    acct = Account.from_mnemonic(json.loads(KEYFILE.read_text())["mnemonic"], account_path="m/44'/60'/0'/0/1")
    now = int(time.time())
    extra = accept.get("extra") or {}
    message = {"from": acct.address, "to": accept["payTo"], "value": PRICE_UNITS, "validAfter": now - 60,
               "validBefore": now + max(60, int(accept.get("maxTimeoutSeconds") or 300)),
               "nonce": "0x" + secrets.token_hex(32)}
    typed = {
        "types": {
            "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                             {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
            "TransferWithAuthorization": [
                {"name": "from", "type": "address"}, {"name": "to", "type": "address"},
                {"name": "value", "type": "uint256"}, {"name": "validAfter", "type": "uint256"},
                {"name": "validBefore", "type": "uint256"}, {"name": "nonce", "type": "bytes32"}],
        },
        "primaryType": "TransferWithAuthorization",
        "domain": {"name": str(extra.get("name") or "USD Coin"), "version": str(extra.get("version") or "2"),
                   "chainId": 8453, "verifyingContract": USDC},
        "message": message,
    }
    signature = acct.sign_typed_data(full_message=typed).signature.hex()
    authorization = {k: (v if k in ("from", "to", "nonce") else str(v)) for k, v in message.items()}
    (folder / "2-authorization.json").write_text(json.dumps(authorization, indent=1))   # public fields only
    payment = {"x402Version": 2, "accepted": accept, "resource": required.get("resource"),
               "payload": {"signature": signature if signature.startswith("0x") else "0x" + signature,
                           "authorization": authorization}}
    value = base64.b64encode(json.dumps(payment, separators=(",", ":")).encode()).decode()
    print(f"buyer {acct.address}: sending the signed authorization")
    status, headers, body = http("POST", URL, BODY, {"PAYMENT-SIGNATURE": value})
    save(folder, "3-paid", status, headers, body)
    print("paid call answered", status)
    response = header(headers, "payment-response", "x-payment-response")
    settled = json.loads(base64.b64decode(response)) if response else {}
    (folder / "4-payment-response.json").write_text(json.dumps(settled, indent=1))
    receipt_jws = ((((settled.get("extensions") or {}).get(oar.EXTENSION) or {}).get("info") or {})
                   .get("receipt") or {}).get("signature") or ""
    receipt = oar.jws_verify(receipt_jws, key) if receipt_jws else None
    checks.update({"paid_status": status, "transaction": settled.get("transaction"), "payer": settled.get("payer"),
                   "receipt_verifies_under_published_key": receipt is not None, "receipt_payload": receipt,
                   "receipt_names_the_transaction": bool(receipt) and receipt.get("transaction") == settled.get("transaction")})
    (folder / "checks.json").write_text(json.dumps(checks, indent=1))
    print(json.dumps(checks, indent=1))
    if status != 200:
        print("answer:", body[:400].decode("utf-8", "replace"))
    print(f"files in {folder}/")
    return 0 if status == 200 and receipt is not None else 1


if __name__ == "__main__":
    sys.exit(main())
