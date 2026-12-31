"""Read-only check of the two test nonces and balance at one block per RPC."""
import datetime
import json
import pathlib
import sys
import urllib.request
from eth_utils import keccak

folder = pathlib.Path("artifacts/nibiashara-carrier-door-2026-12-20/test-20261221T182044Z")
state = json.loads((folder / "authorization-state.json").read_text())
payer = state["payer"]
assert payer.lower() == "0x6E94c380d908531f9822035d6cc4c8D2B0186C9c".lower()
token = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
old_nonce = "0x79a11440fdec975ae72d31fd4a251b021ddbcc28925f5462b95c718ee0227141"
expiry_upper = int(datetime.datetime.fromisoformat(state["sent_at"].replace("Z","+00:00")).timestamp()) + 300
rpc_results = []
for rpc_url in ("https://base-rpc.publicnode.com", "https://mainnet.base.org"):
    def rpc(method, params):
        request = urllib.request.Request(rpc_url, data=json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": method, "params": params
        }).encode(), headers={"Content-Type": "application/json", "User-Agent": "modelmarket-pilot-readonly/1"})
        with urllib.request.urlopen(request, timeout=16) as response:
            result = json.load(response)
        return result["result"]
    try:
        assert int(rpc("eth_chainId", []), 16) == 8453
        block = rpc("eth_getBlockByNumber", ["latest", False])
        number = block["number"]
        stamp = int(block["timestamp"], 16)
        def call(signature, args):
            return int(rpc("eth_call", [{"to": token, "data": "0x" + keccak(text=signature)[:4].hex() + args}, number]), 16)
        arg = payer[2:].lower().rjust(64, "0")
        rpc_results.append({
            "rpc": rpc_url, "block": int(number, 16), "block_timestamp": stamp,
            "old_authorization_used": bool(call("authorizationState(address,bytes32)", arg + old_nonce[2:])),
            "repeat_authorization_used": bool(call("authorizationState(address,bytes32)", arg + state["nonce"][2:])),
            "balance_atomic": call("balanceOf(address)", arg),
            "expired_at_block": stamp > expiry_upper,
        })
    except Exception as exc:
        print("Read failed", rpc_url, type(exc).__name__)
assert rpc_results, "No verified chain response"
observation = {"checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "upper_bound_valid_before": datetime.datetime.fromtimestamp(expiry_upper,datetime.timezone.utc).isoformat(),
               "results": rpc_results}
print(json.dumps(observation,indent=2))
(folder/sys.argv[1]).write_text(json.dumps(observation, indent=2)+"\n")
if sys.argv[1]=="chain-after-expiry.json":
    assert all(r["expired_at_block"] for r in rpc_results)
assert all(not r["old_authorization_used"] and not r["repeat_authorization_used"] and r["balance_atomic"] == 371674 for r in rpc_results)
