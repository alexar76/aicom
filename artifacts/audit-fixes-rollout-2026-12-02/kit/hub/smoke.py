"""Run inside the new image, no network: the stub flag is honoured only outside production; the invoke module loads.

Run it the way the hub runs, from /app with the working directory first on sys.path:
    docker run --rm --network none -w /app -v smoke.py:/tmp/smoke.py:ro --entrypoint python3 IMAGE \
        -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
`python3 /tmp/smoke.py` puts /tmp first and imports the copy in site-packages, which the hub process never loads.
"""
import inspect
import os
import sys

from aimarket_hub import sandbox_trials as s


def flag(**env):
    for name in ("AIMARKET_SANDBOX_STUB_INVOKE", "AIFACTORY_PROD", "AIFACTORY_ENV"):
        os.environ.pop(name, None)
    os.environ.update(env)
    return s.sandbox_stub_invoke_enabled()


assert flag() is False
assert flag(AIMARKET_SANDBOX_STUB_INVOKE="1") is True
for prod in ("1", "true", "yes", "on"):
    assert flag(AIMARKET_SANDBOX_STUB_INVOKE="1", AIFACTORY_PROD=prod) is False, prod
for mode in ("production", "prod", "live"):
    assert flag(AIMARKET_SANDBOX_STUB_INVOKE="1", AIFACTORY_ENV=mode) is False, mode
flag()
from aimarket_hub.hub_routes.invoke_parts import local_delivery  # noqa: E402  (must import with the new module)

gated = "elif sandbox_mode and sandbox_stub_invoke_enabled():" in inspect.getsource(local_delivery)
if "--apex" in sys.argv:
    assert gated, "local_delivery.py is not the main version"
assert os.path.dirname(s.__file__) == os.path.join(os.getcwd(), "aimarket_hub"), s.__file__
print("hub smoke ok;", s.__file__, "factory-error stub gated on sandbox_mode:", gated)
