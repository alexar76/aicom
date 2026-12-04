"""The stub flag is honoured only outside production. Imports sandbox_trials alone (no database, no network)."""
import os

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
print("flag smoke ok;", s.__file__)
