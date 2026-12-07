"""Run inside the new image, no network, from /app the way the hub runs:
    docker run --rm --network none -w /app -v smoke.py:/tmp/smoke.py:ro --tmpfs /app/data:mode=1777 --entrypoint python3 IMAGE \
        -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
"""
import httpx
from aimarket_hub.hub_routes import invoke  # noqa: F401  (the route and its parts import together)
from aimarket_hub.hub_routes.invoke_parts import federated_delivery, local_delivery
from aimarket_hub.provider_errors import provider_error_detail
assert local_delivery.__file__.startswith("/app/"), local_delivery.__file__
assert local_delivery.provider_error_detail is provider_error_detail is federated_delivery.provider_error_detail
assert provider_error_detail(httpx.Response(402, json={"error": "allowance_required", "detail": "x"})) == \
    "Provider returned 402 (allowance_required)"
assert provider_error_detail(httpx.Response(500, json={"error": "db at 10.0.0.5"})) == "Provider returned 500"
assert provider_error_detail(httpx.Response(503, text="Traceback")) == "Provider returned 503"
print("smoke ok")
