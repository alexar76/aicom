"""Smoke test for hub 3.27.0, run inside the new image or venv, offline.

The receipt binding version 3 must be built and verified by this code: named canonicalization and media type,
digests equal to the SHA-256 of the RFC 8785 bytes written out below by hand, the media type rows, the fall back
to the earlier form, and the routes wired to it. The other changes the release carries are checked by presence.
Passes on 3.27.0, fails on every image that ran before it (the version line is the first to fail there).
"""
import hashlib
import inspect
import os
import tempfile

os.chdir(tempfile.mkdtemp())
for name in [k for k in os.environ if k.startswith(("AIMARKET_", "AIFACTORY_", "DATABASE_URL"))]:
    del os.environ[name]
os.environ.update({"AIMARKET_AUTO_CRAWL": "0", "AIMARKET_FEDERATION_ASSAY": "0", "AIFACTORY_CRYPTO_ENABLED": "0"})

import aimarket_hub

assert aimarket_hub.__version__ == "3.27.0", aimarket_hub.__version__

from aimarket_hub import api, api_models, observed_sellers, rfc8785, sandbox_trials
from aimarket_hub import receipt_binding as rb
from aimarket_hub.hub_routes import invoke, verification
from aimarket_hub.hub_routes.invoke_parts import federated_delivery
from aimarket_hub.signing import Signer

sha = lambda text: hashlib.sha256(text.encode()).hexdigest()
assert rfc8785.canonicalize({"b": [1e21, 1e-07, 21.0, 0.1 + 0.2], "a": "\u20ac"}).decode() == \
    '{"a":"\u20ac","b":[1e+21,1e-7,21,0.30000000000000004]}'

signer = Signer(os.path.join(tempfile.mkdtemp(), "key"))
key = signer.public_key_b64
answer = {"success": True, "result": {"temperature_c": 21.0, "trend": 1e-07, "city": "Z\u00fcrich"},
          "receipt": {"nonce": "rcpt_smoke"}}
common = dict(input_payload={"days": 2.0}, client_nonce="smoke-nonce-01", hub_url="https://hub.test", signer=signer)

b = rb.build(answer, version=3, **common)
assert [k for k in b if k != "signature"] == list(rb.BINDING_FIELDS_V3), list(b)
assert (b["v"], b["canonicalization"], b["output_media_type"], b["payment"]) == (3, "rfc8785", "application/json", None)
assert b["output_sha256"] == sha('{"city":"Z\u00fcrich","temperature_c":21,"trend":1e-7}')
assert b["input_sha256"] == sha('{"days":2}')
seen = rb.verify(b, public_key_b64=key, response=answer, input_payload={"days": 2}, client_nonce="smoke-nonce-01",
                 content_type="application/json; charset=utf-8")
assert seen["valid"] and seen["media_type_matches"] and seen["media_type_parameters_match"] is False, seen
html = rb.verify(b, public_key_b64=key, response=answer, content_type="text/html")
assert html["media_type_matches"] is False and html["valid"] is False and html["output_matches"], html
assert "media_type_matches" not in rb.verify(b, public_key_b64=key, response=answer)
assert not rb.verify(dict(b, v=2), public_key_b64=key)["signature_valid"]
edited = dict(answer, result=dict(answer["result"], temperature_c=21.5))
assert rb.verify(b, public_key_b64=key, response=edited)["output_matches"] is False

legacy = rb.build(answer, **common)
assert legacy["v"] == 1 and "canonicalization" not in legacy
assert rb.verify(legacy, public_key_b64=key, response=answer, input_payload={"days": 2.0})["valid"]
too_big = rb.build(dict(answer, result={"wei": 10 ** 18 + 1}), version=3, **common)
assert too_big["v"] == 1
assert rb.requested_version({"X-Receipt-Binding-Version": "3"}) == 3 and rb.requested_version({}) == 2

assert "requested_version" in inspect.getsource(invoke) and "content_type" in inspect.getsource(verification)
assert "X-Receipt-Binding-Version" in inspect.getsource(api)
assert "content_type" in api_models.ReceiptVerifyRequest.model_fields
# Carried by the same release: retention (c59057222), the observed-route network (6148708ea), slow DNS (f34202a83).
assert callable(sandbox_trials.purge_sandbox_trials) and callable(observed_sellers._networks_to_try)
assert "DNSCheckTimeout" in inspect.getsource(federated_delivery._fed_call_peer)
print("SMOKE-OK 3.27.0 binding-v3")
