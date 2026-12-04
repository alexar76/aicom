"""Run inside the new image, no network, from /app the way the hub runs (see the 12-02 kit's note):
    docker run --rm --network none -w /app -v smoke.py:/tmp/smoke.py:ro --tmpfs /app/data --entrypoint python3 IMAGE \
        -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
"""
import tempfile, time
import aimarket_hub.signing as signing
from aimarket_hub.signing import Signer
from aimarket_hub.validator import validate_manifest
from aimarket_hub import federation_assay, crawler  # noqa: F401  (both must import with the new modules)
assert signing.__file__.startswith("/app/"), signing.__file__
peer = Signer(tempfile.mkdtemp() + "/k")
m = {"protocol_version": "v2", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
     "hub": "https://stranger.example", "signer_public_key": peer.public_key_b64,
     "tools": [{"name": "t", "description": "probe tool", "endpoint": "https://stranger.example/t", "method": "POST", "price_usd": 0.01,
                "input_schema": {"type": "object"}}]}
m["signature"] = peer.sign_canonical(Signer.object_canonical(m))
assert validate_manifest(m) == [], validate_manifest(m)
assert peer.verify_manifest_signature(m, peer.public_key_b64)
m2 = dict(m); m2["signature"] = peer.sign_canonical(peer.manifest_canonical(m))
assert not peer.verify_manifest_signature(m2, peer.public_key_b64)
o = dict(m); o.pop("signature"); o["signature"] = peer.sign_manifest(o)
assert peer.verify_manifest_signature(o, peer.public_key_b64)
print("smoke ok")
