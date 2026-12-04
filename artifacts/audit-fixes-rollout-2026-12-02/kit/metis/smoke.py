"""Run inside the new image, no network: a test config gets the mock, production mode refuses it."""
import os

from metis.config import ModelSlot, ProviderKind, RuntimeConfig
from metis.models.provider import create_provider

SLOT = ModelSlot(name="base", provider=ProviderKind.MOCK, model="mock")
NAMES = ("METIS_PRODUCTION", "SUPERBRAIN_PRODUCTION", "COGNITIVE_PRODUCTION", "AIFACTORY_PROD",
         "AIFACTORY_PRODUCTION", "AIFACTORY_ENV")


def refused(config, **env):
    for name in NAMES:
        os.environ.pop(name, None)
    os.environ.update(env)
    try:
        create_provider(SLOT, config)
    except RuntimeError as exc:
        return "production" in str(exc)
    return False


def config(production=False):
    # model_construct: no validation, so no DNS lookup of the search hosts (the smoke runs without a network).
    return RuntimeConfig.model_construct(allow_test_provider=True, production=production)


assert not refused(config()), "a test config must still get the mock"
assert refused(config(), METIS_PRODUCTION="1")
assert refused(config(), AIFACTORY_PROD="true")
assert refused(config(production=True))
print("metis smoke ok")
