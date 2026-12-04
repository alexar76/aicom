"""Run inside the new image, no network: the production flag, the verify gate and the per-device feeder token."""
import os

from gaia import app as a
from gaia.devices.feeder import feeder_token


def env(**kw):
    for k in ("AIFACTORY_PROD", "GAIA_VERIFY_AUTH", "GAIA_SIM_CONTROL", "GAIA_FEEDER_TOKEN",
              "GAIA_FEEDER_TOKEN__FEEDER_IOT_01"):
        os.environ.pop(k, None)
    os.environ.update(kw)


for value in ("1", "true", "yes", "on", "TRUE"):
    env(AIFACTORY_PROD=value)
    assert a.verify_token_required() and not a.sim_control_enabled(), value
    env(AIFACTORY_PROD=value, GAIA_VERIFY_AUTH="0")
    assert a.verify_token_required(), ("GAIA_VERIFY_AUTH=0 opened verify in production", value)
env()
assert not a.verify_token_required() and a.sim_control_enabled()
env(GAIA_VERIFY_AUTH="1")
assert a.verify_token_required()
env(GAIA_FEEDER_TOKEN="shared")
assert feeder_token("feeder-iot-01") == "shared" and feeder_token() == "shared"
env(GAIA_FEEDER_TOKEN="shared", GAIA_FEEDER_TOKEN__FEEDER_IOT_01="own")
assert feeder_token("feeder-iot-01") == "own" and feeder_token("feeder-iot-02") == "shared"
print("gaia smoke ok")
