"""Run inside the new image without a network: a federated call goes to the checked address, or not at all."""
import asyncio, importlib, os, socket, tempfile
for name in [n for n, v in os.environ.items() if v == ""]:   # the image carries the names of its settings, without values
    del os.environ[name]
os.environ["AIFACTORY_DATA_ROOT"] = tempfile.mkdtemp()
os.environ["AIMARKET_FEDERATION_HUB_URL"] = "https://hub.example.com"
import web.backend.main  # noqa: F401  the whole application imports
from web.backend.api import ai_market_protocol_v2 as v2
for m in ("auto_listing", "database", "factory_bridge", "chain_net", "acex_ipo", "acex_audit", "crawler", "publish", "subcontract"):
    importlib.import_module("aimarket_hub." + m)
def answer(ip):
    socket.getaddrinfo = lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]
answer("93.184.216.34")
url, headers, ext = asyncio.run(v2._federation_target("/ai-market/v2/search"))
assert url == "https://93.184.216.34/ai-market/v2/search" and headers["Host"] == "hub.example.com" == ext["sni_hostname"], (url, headers, ext)
answer("10.0.0.5")
try:
    asyncio.run(v2._federation_target("/x")); raise SystemExit("a private address was accepted")
except v2._FederationUrlUnsafe:
    pass
print("SMOKE-OK factory")
