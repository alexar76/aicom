"""The one paid test lookup of the Ni Biashara pilot: USDOT 44110 on carrier-authority-check-03.

Our letter of 10 December promised it before the window opens: one paid lookup for USDOT 44110 (Greyhound Lines Inc.),
compared with the public FMCSA SAFER record. The wallet owner runs it, from the repository root:

    uv run --project aimarket-hub python artifacts/nibiashara-carrier-door-2026-12-20/pay_test.py          # quote only
    uv run --project aimarket-hub python artifacts/nibiashara-carrier-door-2026-12-20/pay_test.py --pay    # pays

Pays exactly 30000 USDC units ($0.03) on Base from index 1 of ~/.aicom-base-deployer-v4.json (the second payer, as in
artifacts/x402-paid-example-2026-11-30) to Ni Biashara's 0x403b…7055, by an EIP-3009 authorization in a x402 v2
PAYMENT-SIGNATURE header; their facilitator settles it, so no gas is spent from the wallet. Refuses any other price,
recipient, token, network or resource before anything is signed, and refuses to run twice (a state file is written
before the paid request goes out). Prints no key or mnemonic. Without --pay it reads no key and pays nothing.
Saves the quote, the paid answer and the settlement into ./nb-test-<UTC time>/.

--via HOST sends the requests to Ni Biashara out of that ssh host (their FMCSA source seems to refuse calls that reach
them through Europe, see README, 24 December). It is an ssh port forward: TLS runs from this machine to them, so the host
sees neither the key nor the signed payment. Refused unless Cloudflare then places the caller in the US.
"""
from __future__ import annotations

import argparse
import atexit
import base64
import http.client
import json
import pathlib
import secrets
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "aimarket-hub"))

from aimarket_hub.escrow_bridge import eip712  # noqa: E402

URL = "https://agents.nibiashara.biz/shelf/carrier-authority-check-03?dot=44110"
RESOURCE = "https://agents.nibiashara.biz/shelf/carrier-authority-check-03"
HOST = "agents.nibiashara.biz"
PAY_TO = "0x403b72e2EdbC9dB738e09D3064a6A54f8A027055"
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
NETWORK = "eip155:8453"
CHAIN_ID = 8453
PRICE_UNITS = 30000
RPCS = ("https://base-rpc.publicnode.com", "https://mainnet.base.org")
KEYFILE = pathlib.Path.home() / ".aicom-base-deployer-v4.json"
STATE = pathlib.Path.home() / ".aicom-nibiashara-test-20261220.json"
HEADERS = {"accept": "application/json", "user-agent": "modelmarket-pilot-test/1 (+https://modelmarket.dev)",
           "X-ModelMarket-Pilot": "1"}


TUNNEL_PORT = 0  # local end of the ssh forward when --via is given


def open_tunnel(via: str) -> None:
    """Forward a local port to Ni Biashara through ``via`` and check that they then see a US caller."""
    global TUNNEL_PORT
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    ssh = subprocess.Popen(["ssh", "-N", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes",
                            "-L", f"127.0.0.1:{port}:{HOST}:443", "--", via], stdin=subprocess.DEVNULL)
    atexit.register(ssh.terminate)
    for _ in range(60):
        if ssh.poll() is not None:
            raise SystemExit(f"ssh to {via} failed; nothing signed")
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(0.5)
    else:
        raise SystemExit(f"no tunnel through {via} after 30 s; nothing signed")
    TUNNEL_PORT = port
    status, _, body = tunnelled("/cdn-cgi/trace", {"user-agent": HEADERS["user-agent"]})
    trace = dict(line.split("=", 1) for line in body.decode().splitlines() if "=" in line)
    print(f"through {via}: Cloudflare location {trace.get('colo')}, country {trace.get('loc')}")
    if status != 200 or trace.get("loc") != "US":
        raise SystemExit("the request would not leave from the US; nothing signed")


def tunnelled(path: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    raw = socket.create_connection(("127.0.0.1", TUNNEL_PORT), timeout=120)
    connection = http.client.HTTPSConnection(HOST, timeout=120)
    # The certificate is checked against their name, not against the local end of the tunnel.
    connection.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=HOST)
    try:
        connection.request("GET", path, headers=headers)
        answer = connection.getresponse()
        return answer.status, dict(answer.getheaders()), answer.read()
    finally:
        connection.close()


def get(headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    if TUNNEL_PORT:
        return tunnelled(URL.split(HOST, 1)[1], headers)
    request = urllib.request.Request(URL, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=120) as answer:
            return answer.status, dict(answer.headers.items()), answer.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()


def header(headers: dict[str, str], name: str) -> str:
    return next((v for k, v in headers.items() if k.lower() == name.lower()), "")


def usdc_balance(address: str) -> int:
    data = "0x70a08231" + address[2:].lower().rjust(64, "0")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": USDC, "data": data}, "latest"]}).encode()
    last = None
    for rpc in RPCS:
        request = urllib.request.Request(rpc, data=body, headers={"content-type": "application/json",
                                                                  "user-agent": HEADERS["user-agent"]})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return int(json.loads(answer.read())["result"], 16)
        except (urllib.error.URLError, KeyError, ValueError) as error:
            last = error
    raise SystemExit(f"could not read the USDC balance ({last}); nothing signed")


def buyer():
    from eth_account import Account

    phrase = json.loads(KEYFILE.read_text()).get("mnemonic")
    if not phrase:
        raise SystemExit(f"{KEYFILE} holds no mnemonic")
    Account.enable_unaudited_hdwallet_features()
    return Account.from_mnemonic(phrase, account_path="m/44'/60'/0'/0/1")


def checked_offer(headers: dict[str, str], body: bytes) -> tuple[dict, dict]:
    raw = header(headers, "payment-required")
    quote = json.loads(base64.b64decode(raw)) if raw else json.loads(body)
    resource = quote.get("resource") or {}
    if quote.get("x402Version") != 2 or str(resource.get("url", "")).split("?")[0] != RESOURCE:
        raise SystemExit(f"not the expected x402 v2 quote for {RESOURCE}: {json.dumps(quote)[:300]}")
    for accept in quote.get("accepts") or []:
        if (accept.get("scheme") == "exact" and accept.get("network") == NETWORK
                and str(accept.get("asset", "")).lower() == USDC.lower()
                and str(accept.get("payTo", "")).lower() == PAY_TO.lower()
                and str(accept.get("amount")) == str(PRICE_UNITS)
                and (accept.get("extra") or {}).get("name") == "USD Coin"
                and str((accept.get("extra") or {}).get("version")) == "2"):
            return quote, accept
    raise SystemExit(f"no offer of exactly {PRICE_UNITS} USDC units to {PAY_TO} on Base: {json.dumps(quote)[:400]}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pay", action="store_true", help="sign and pay the quote (0.03 USDC)")
    parser.add_argument("--via", metavar="HOST", help="send the requests out of this ssh host, which must be in the US")
    args = parser.parse_args()
    if args.via:
        open_tunnel(args.via)

    folder = pathlib.Path(f"nb-test-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}")
    status, headers, body = get(HEADERS)
    if status != 402:
        raise SystemExit(f"expected 402, got {status}: {body[:300]!r}")
    quote, accept = checked_offer(headers, body)
    print(f"quote: {accept['amount']} USDC units to {accept['payTo']} on {accept['network']}, "
          f"valid {accept.get('maxTimeoutSeconds')} s, resource {quote['resource']['url']}")
    if not args.pay:
        print("quote only; run again with --pay to pay it")
        return 0
    if STATE.exists():
        raise SystemExit(f"{STATE} exists: a paid request was already sent. Look at it before paying again.")

    account = buyer()
    payer = account.address
    balance = usdc_balance(payer)
    print(f"payer {payer}, USDC balance {balance / 1e6:.6f}")
    if balance < PRICE_UNITS:
        raise SystemExit("not enough USDC on the payer; nothing signed")

    stamp = int(time.time())
    ttl = min(int(accept.get("maxTimeoutSeconds") or 300), 300)
    auth = {"from": payer, "to": PAY_TO, "value": str(PRICE_UNITS), "validAfter": str(stamp - 60),
            "validBefore": str(stamp + ttl), "nonce": "0x" + secrets.token_hex(32)}
    digest = eip712.transfer_authorization_digest(
        sender=payer, recipient=PAY_TO, value=PRICE_UNITS, valid_after=int(auth["validAfter"]),
        valid_before=int(auth["validBefore"]), nonce=auth["nonce"], token_name="USD Coin", token_version="2",
        chain_id=CHAIN_ID, token_address=USDC)
    signed = account.unsafe_sign_hash(digest)
    signature = "0x" + signed.signature.hex().removeprefix("0x")
    if not eip712.addresses_equal(eip712.recover_transfer_signer(signature, digest) or "", payer):
        raise SystemExit("own signature did not verify; nothing sent")
    payment = {"x402Version": 2, "resource": quote["resource"], "accepted": accept,
               "payload": {"signature": signature, "authorization": auth}}
    value = base64.b64encode(json.dumps(payment, separators=(",", ":")).encode()).decode()

    STATE.write_text(json.dumps({"sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "payer": payer,
                                 "nonce": auth["nonce"], "url": URL}, indent=2) + "\n")
    STATE.chmod(0o600)
    status, paid_headers, paid_body = get({**HEADERS, "PAYMENT-SIGNATURE": value})

    folder.mkdir()
    (folder / "quote.json").write_text(json.dumps(quote, indent=2) + "\n")
    (folder / "paid-status.txt").write_text(f"{status}\n")
    (folder / "paid-headers.json").write_text(json.dumps(paid_headers, indent=2) + "\n")
    (folder / "paid-body.raw").write_bytes(paid_body)
    settle_raw = header(paid_headers, "payment-response") or header(paid_headers, "x-payment-response")
    settle = {}
    if settle_raw:
        try:
            settle = json.loads(base64.b64decode(settle_raw))
        except ValueError:
            settle = {"raw": settle_raw}
        (folder / "settlement.json").write_text(json.dumps(settle, indent=2) + "\n")
    print(f"paid answer {status}; settlement {json.dumps(settle)[:300]}")
    print(f"body: {paid_body[:600].decode(errors='replace')}")
    print(f"saved in {folder.resolve()}")
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
