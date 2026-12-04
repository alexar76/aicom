"""The compact-manifest smoke for the Independent hub's venv (no /app there, and no schema directory: the hub uses the
validator's fallback check). Run from /tmp with the venv's python and a clean environment, as indep_compactsig.sh does.
Must pass in the new venv and fail in the old one."""
import sys
import tempfile
import time

import aimarket_hub.signing as signing
from aimarket_hub import crawler, federation_assay  # noqa: F401  (both must import with the new modules)
from aimarket_hub.signing import Signer
from aimarket_hub.validator import validate_manifest

assert signing.__file__.startswith(sys.prefix), (signing.__file__, sys.prefix)
peer = Signer(tempfile.mkdtemp() + "/k")
m = {"protocol_version": "v2", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
     "hub": "https://stranger.example", "signer_public_key": peer.public_key_b64,
     "tools": [{"name": "t", "description": "probe tool", "endpoint": "https://stranger.example/t", "method": "POST",
                "price_usd": 0.01, "input_schema": {"type": "object"}}]}
m["signature"] = peer.sign_canonical(Signer.object_canonical(m))
assert validate_manifest(m) == [], validate_manifest(m)
assert peer.verify_manifest_signature(m, peer.public_key_b64), "compact form refused"
m2 = dict(m)
m2["signature"] = peer.sign_canonical(peer.manifest_canonical(m))
assert not peer.verify_manifest_signature(m2, peer.public_key_b64)
o = dict(m)
o.pop("signature")
o["signature"] = peer.sign_manifest(o)
assert peer.verify_manifest_signature(o, peer.public_key_b64)
print("smoke ok", signing.__file__)
