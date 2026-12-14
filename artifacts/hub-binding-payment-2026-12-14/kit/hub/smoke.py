"""Run inside the new image, no network, from /app:
    docker run --rm --network none -w /app -v smoke.py:/tmp/smoke.py:ro --tmpfs /app/data --entrypoint python3 IMAGE \
        -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
Fails on the running 3.22.9 image (no version 2 binding), passes on the new one."""
import tempfile
import aimarket_hub
from aimarket_hub import receipt_binding
from aimarket_hub.signing import Signer
from aimarket_hub.api_models import ReceiptVerifyRequest
import os, py_compile
# The route modules open the database when imported, so they are compiled here, not imported; the hub's
# health after the switch is what shows they load.
_pkg = os.path.dirname(aimarket_hub.__file__)
for _f in ("hub_routes/invoke.py", "hub_routes/verification.py", "hub_routes/invoke_parts/local_admission.py",
           "hub_routes/invoke_parts/federated_admission.py"):
    py_compile.compile(os.path.join(_pkg, _f), cfile="/tmp/" + _f.replace("/", "_") + "c", doraise=True)
assert receipt_binding.__file__.startswith("/app/"), receipt_binding.__file__
assert aimarket_hub.__version__ == "3.23.0", aimarket_hub.__version__
assert "payment_nonce" in ReceiptVerifyRequest.model_fields
s = Signer(tempfile.mkdtemp() + "/k")
answer = {"success": True, "result": {"x": 1}, "receipt": {"nonce": "rcpt_1"}}
pay = receipt_binding.x402_payment({"ok": True, "nonce": "0x" + "a1" * 32, "payer": "0x" + "6e" * 20}, network="eip155:8453")
b = receipt_binding.build(answer, input_payload={"q": 1}, client_nonce=None, hub_url="https://h", signer=s, payment=pay)
assert b["v"] == 2 and receipt_binding.binding_canonical(b).startswith("receipt_binding:2|")
k = s.public_key_b64
assert receipt_binding.verify(b, public_key_b64=k, payment_nonce="0x" + "a1" * 32)["valid"]
assert not receipt_binding.verify(b, public_key_b64=k, payment_nonce="0x" + "b2" * 32)["valid"]
v1 = receipt_binding.build(answer, input_payload={"q": 1}, client_nonce="nonce-0001", hub_url="https://h", signer=s)
assert v1["v"] == 1 and receipt_binding.binding_canonical(v1).startswith("receipt_binding:1|")
assert receipt_binding.verify(v1, public_key_b64=k)["valid"]
print("smoke ok")
