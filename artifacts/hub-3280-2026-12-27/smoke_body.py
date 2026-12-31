"""Smoke test for hub 3.28.0, run inside the new image or venv, offline.

A genuine AWS Nitro document must pass at its own time with its own PCR0 and be refused for every other question; a
changed byte, a debug enclave and a missing expectation are refused. The plugin aimarket-tee, where installed, must load
on the rewritten module, add no route and describe itself as a library. Fails on 3.27.0 at the version line.
"""
import base64
import os
import tempfile

os.chdir(tempfile.mkdtemp())
for name in [k for k in os.environ if k.startswith(("AIMARKET_", "AIFACTORY_", "DATABASE_URL"))]:
    del os.environ[name]
os.environ.update({"AIMARKET_AUTO_CRAWL": "0", "AIMARKET_FEDERATION_ASSAY": "0", "AIFACTORY_CRYPTO_ENABLED": "0"})

import aimarket_hub

assert aimarket_hub.__version__ == "3.28.0", aimarket_hub.__version__

from aimarket_hub import landing, nitro_attestation as nitro, tee_attestation as tee

REAL = {}
doc, debug = REAL["document"], REAL["debug_mode"]
pcr0 = nitro.read_pcrs(base64.b64decode(doc["base64"]))[0]
check = lambda text=doc["base64"], **kw: tee.verify_nitro_attestation(text, **{"expected_pcr0": pcr0, "now": doc["at"], **kw})
good = check()
assert good["valid"] and good["pcrs"]["0"] == pcr0, good
for change in ({"now": None}, {"expected_pcr0": "22" * 48}, {"expected_pcr0": None}, {"expected_nonce": b"mine"}):
    assert not check(**change)["valid"], change
raw = bytearray(base64.b64decode(doc["base64"]))
for at in (len(raw) - 1, len(raw) // 2, 40):
    raw[at] ^= 1
    assert not check(base64.b64encode(bytes(raw)).decode())["valid"], at
    raw[at] ^= 1
assert not check(debug["base64"], now=debug["at"])["valid"]

page = open(landing.__file__, encoding="utf-8").read()
assert "Intel TDX" not in page and "Compliance ready" not in page and "Adds no hook to the hub" in page

from aimarket_hub.plugin import PluginRegistry

try:
    from aimarket_tee.plugin import TEEPlugin
except ModuleNotFoundError:
    said = "no plugin"
else:
    info = TEEPlugin().plugin_info()
    assert info["version"] == "3.0.0" and "TDX" not in info["description"], info
    assert "register_routes" not in TEEPlugin()._list_hooks(), TEEPlugin()._list_hooks()
    said = "aimarket-tee 3.0.0"
assert callable(PluginRegistry)
print("SMOKE-OK 3.28.0 nitro, " + said)
