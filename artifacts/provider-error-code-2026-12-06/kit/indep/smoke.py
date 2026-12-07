"""Run with the venv's python (indep_provcode.sh does it, env -i); the old venv must fail it."""
import os, sys, tempfile
work = tempfile.mkdtemp(prefix="provcode-smoke-"); os.makedirs(os.path.join(work, "data")); os.chdir(work)
import httpx
from aimarket_hub.hub_routes import invoke  # noqa: F401  (the route and its parts import together)
from aimarket_hub.hub_routes.invoke_parts import federated_delivery, local_delivery
from aimarket_hub.provider_errors import provider_error_detail
assert local_delivery.__file__.startswith(sys.prefix), (local_delivery.__file__, sys.prefix)
assert local_delivery.provider_error_detail is provider_error_detail is federated_delivery.provider_error_detail
assert provider_error_detail(httpx.Response(402, json={"error": "allowance_required", "detail": "x"})) == \
    "Provider returned 402 (allowance_required)"
assert provider_error_detail(httpx.Response(500, json={"error": "db at 10.0.0.5"})) == "Provider returned 500"
print("smoke ok")
