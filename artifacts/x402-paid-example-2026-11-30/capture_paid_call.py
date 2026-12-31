"""One paid call to modelmarket.dev's invoke route, with the whole exchange kept.

For Sankalp Gilda's question (OWASP Slack, 2026-11-24): a real example of the signed records
around an x402 settlement. Saves the 402, the paid answer, the PAYMENT-RESPONSE and the checks
into ./capture-<UTC time>/.

How this route is paid (found on 2026-11-30: a PAYMENT-SIGNATURE alone is refused, "a signature
without a chain receipt is not a payment"): the buyer signs USDC transferWithAuthorization over
the nonce of the 402, sends that transaction itself, then repeats the call with
X-Payment: <tx hash>, X-Payment-Nonce and X-Payment-Secret.

The wallet owner runs it, from the repository root:

    uv run --project aimarket-hub python artifacts/x402-paid-example-2026-11-30/capture_paid_call.py --pay

Pays exactly 2000 USDC units ($0.002) on Base from index 1 of ~/.aicom-base-deployer-v4.json
(the second payer, as in artifacts/crypto-data-rollout-2026-11-22/pay_once.py) to
0x1218...Ad0a, plus gas in ETH. Refuses any other price, recipient or token before anything is
signed; eth_estimateGas runs the transfer on the node before it is sent, so a bad signature or
an empty balance stops the run with nothing spent. Prints no key, mnemonic or payment secret;
the saved bodies have the payment secret blanked. Without --pay it reads no key.
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "hestia-agents"))

from aimarket_hub import x402_bridge  # noqa: E402
from aimarket_hub import x402_offer_receipt as oar  # noqa: E402

HUB = "https://modelmarket.dev"
URL = HUB + "/ai-market/v2/invoke"
BODY = {"product_id": "weather-witness", "capability_id": "weather.witness@v1", "input": {"city": "Berlin"}}
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
PAY_TO = "0x1218ff36C5d2e3B6A565CdB1A8B1AcCFc606Ad0a"   # payTo of the hub's signed offer, 2026-11-30
PRICE_UNITS = 2000
RPC = "https://base-rpc.publicnode.com"
RECEIPT_RPCS = ("https://mainnet.base.org", "https://base-rpc.publicnode.com")
KEYFILE = pathlib.Path.home() / ".aicom-base-deployer-v4.json"
# Written (mode 0600) before the payment is sent, so a run cut short can still redeem what it paid.
STATE = pathlib.Path.home() / ".aicom-x402-paid-example.json"


def http(url: str, body: dict, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "content-type": "application/json", "user-agent": "aimarket-x402-example/1", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=120) as answer:
            return answer.status, dict(answer.headers.items()), answer.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()


def rpc(method: str, params: list, url: str = RPC):
    _, _, raw = http(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    answer = json.loads(raw)
    if "error" in answer:
        raise SystemExit(f"RPC {method} refused: {answer['error']}")
    return answer["result"]


def header(headers: dict[str, str], *names: str) -> str:
    wanted = {name.lower() for name in names}
    return next((value for key, value in headers.items() if key.lower() in wanted), "")


def save(folder: pathlib.Path, name: str, status: int, headers: dict[str, str], body: bytes) -> None:
    (folder / f"{name}.headers.json").write_text(json.dumps({"status": status, "headers": headers}, indent=1))
    try:
        doc = json.loads(body)
        if isinstance(doc, dict) and "payment_secret" in doc:
            doc["payment_secret"] = "<blanked>"
        else:
            (folder / f"{name}.raw").write_bytes(body)   # the bytes as received, for delivery checks
        body = json.dumps(doc, indent=1, ensure_ascii=False).encode()
    except ValueError:
        pass
    (folder / f"{name}.body.json").write_bytes(body)


def buyer():
    from eth_account import Account

    phrase = json.loads(KEYFILE.read_text()).get("mnemonic")
    if not isinstance(phrase, str):
        raise SystemExit(f"{KEYFILE} holds no mnemonic")
    Account.enable_unaudited_hdwallet_features()
    return Account.from_mnemonic(phrase, account_path="m/44'/60'/0'/0/1")


def redeem(folder: pathlib.Path, hub_key: bytes, checks: dict, tx_hash: str, nonce: str, secret: str) -> int:
    for _ in range(60):
        receipt = next((r for r in (rpc("eth_getTransactionReceipt", [tx_hash], url) for url in RECEIPT_RPCS) if r), None)
        if receipt:
            break
        time.sleep(2)
    else:
        raise SystemExit(f"no receipt yet for {tx_hash}; run again later: it redeems from {STATE}")
    print(f"mined in block {int(receipt['blockNumber'], 16)}, status {receipt['status']}")
    if receipt["status"] != "0x1":
        raise SystemExit("the transfer reverted; nothing was paid")
    paid = {"X-Payment": tx_hash, "X-Payment-Nonce": nonce, "X-Payment-Secret": secret,
            "X-Receipt-Binding-Version": "3"}
    (folder / "3-request.json").write_text(json.dumps({"url": URL, "body": BODY, "payment_nonce": nonce}, indent=1))
    for _ in range(20):
        status, headers, body = http(URL, BODY, paid)
        if status not in (402, 409, 425):   # the hub may not see the transaction on its RPC yet
            break
        time.sleep(4)
    save(folder, "3-paid", status, headers, body)
    print("paid call answered", status)
    settled = x402_bridge.settlement(headers)
    (folder / "4-payment-response.json").write_text(json.dumps(settled, indent=1))
    receipt_ext = (((settled.get("extensions") or {}).get(oar.EXTENSION) or {}).get("info") or {}).get("receipt") or {}
    receipt_payload = oar.jws_verify(receipt_ext.get("signature") or "", hub_key) if receipt_ext else None
    checks.update({"paid_status": status, "transaction_sent": tx_hash, "block": int(receipt["blockNumber"], 16),
                   "transaction_in_payment_response": settled.get("transaction"), "payer": settled.get("payer"),
                   "receipt_verifies_under_hub_key": receipt_payload is not None,
                   "receipt_payload": receipt_payload})
    (folder / "checks.json").write_text(json.dumps(checks, indent=1))
    print(json.dumps(checks, indent=1))
    print(f"files in {folder}/")
    if status == 200:
        STATE.unlink(missing_ok=True)
    return 0 if status == 200 and receipt_payload is not None else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pay", action="store_true", help="sign and send the payment ($0.002 USDC + gas)")
    args = parser.parse_args()

    folder = pathlib.Path(time.strftime("capture-%Y%m%dT%H%M%SZ", time.gmtime()))
    folder.mkdir()
    with urllib.request.urlopen(HUB + "/.well-known/agent-marketplace", timeout=30) as answer:
        well_known = answer.read()
    (folder / "agent-marketplace.json").write_bytes(well_known)
    hub_key = base64.b64decode(json.loads(well_known)["signer_public_key"])
    checks: dict[str, object] = {}

    if STATE.exists():
        saved = json.loads(STATE.read_text())
        print(f"redeeming the payment a previous run sent: {saved['tx']}")
        return redeem(folder, hub_key, checks, saved["tx"], saved["nonce"], saved["secret"])

    status, headers, body = http(URL, BODY)
    save(folder, "1-unpaid", status, headers, body)
    if status != 402:
        print(f"expected 402, got {status}; nothing paid")
        return 1
    quote = json.loads(body)
    required = json.loads(base64.b64decode(header(headers, "payment-required")))
    offer_jws = required["extensions"][oar.EXTENSION]["info"]["offers"][0]["signature"]
    (folder / "1-offer.jws").write_text(offer_jws)
    offer = oar.jws_verify(offer_jws, hub_key)
    checks.update({"offer_verifies_under_hub_key": offer is not None, "offer_payload": offer})
    print("signed offer:", json.dumps(offer))
    accept = quote["accepts"][0]
    extra = accept.get("extra") or {}
    terms = (offer is not None and offer["payTo"].lower(), offer is not None and offer["amount"],
             offer is not None and offer["asset"].lower(), str(quote.get("pay_to", "")).lower(),
             str(accept.get("maxAmountRequired")), quote.get("binding"))
    if terms != (PAY_TO.lower(), str(PRICE_UNITS), USDC.lower(), PAY_TO.lower(), str(PRICE_UNITS), "eip3009"):
        print(f"unexpected terms, nothing signed: {terms}")
        return 1
    if not args.pay:
        (folder / "checks.json").write_text(json.dumps(checks, indent=1))
        print(f"no --pay: stopped before reading any key. Files in {folder}/")
        return 0

    from hestia_agents.x402 import calldata

    acct = buyer()
    me = acct.address
    usdc = int(rpc("eth_call", [{"to": USDC, "data": "0x70a08231" + me[2:].lower().zfill(64)}, "latest"]), 16)
    eth = int(rpc("eth_getBalance", [me, "latest"]), 16)
    print(f"buyer {me}: {usdc / 1e6} USDC, {eth / 1e18:.6f} ETH")
    if usdc < PRICE_UNITS or eth < 2 * 10**12:
        raise SystemExit("not enough USDC or ETH for gas on the buyer address; nothing was sent")

    message = {"from": me, "to": quote["pay_to"], "value": PRICE_UNITS, "validAfter": 0,
               "validBefore": int(quote["expires_at"]), "nonce": quote["nonce"]}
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
    data = calldata(typed, signature if signature.startswith("0x") else "0x" + signature)
    (folder / "2-authorization.json").write_text(json.dumps(message, indent=1))   # public fields only

    tip = int(rpc("eth_maxPriorityFeePerGas", []), 16)
    base_fee = int(rpc("eth_getBlockByNumber", ["latest", False])["baseFeePerGas"], 16)
    tx = {"to": USDC, "data": data, "value": 0, "chainId": 8453,
          "nonce": int(rpc("eth_getTransactionCount", [me, "pending"]), 16),
          "maxPriorityFeePerGas": tip, "maxFeePerGas": 2 * base_fee + tip}
    # The node runs the transfer here: a wrong signature or domain stops the run, nothing spent.
    tx["gas"] = int(int(rpc("eth_estimateGas", [{"from": me, "to": USDC, "data": data}]), 16) * 1.3)
    signed_tx = acct.sign_transaction(tx)
    tx_hash = "0x" + signed_tx.hash.hex().removeprefix("0x")
    STATE.touch(mode=0o600)
    STATE.write_text(json.dumps({"tx": tx_hash, "secret": quote["payment_secret"], "nonce": quote["nonce"]}))
    raw = signed_tx.raw_transaction.hex()
    sent = rpc("eth_sendRawTransaction", [raw if raw.startswith("0x") else "0x" + raw])
    print(f"sent {sent}; waiting for the receipt")
    return redeem(folder, hub_key, checks, tx_hash, quote["nonce"], quote["payment_secret"])


if __name__ == "__main__":
    sys.exit(main())
