"""Two-hop GAIA switch (gaia/docs/ROLLING-DEPLOY.md): stage a bridge and a primary from one image, then promote()."""
import copy, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import rollout_container as rc
from gaia_handoff import promote, probe, locked, run

KIT = Path(__file__).parent
NAME, IMAGE, STAMP = "gaia-gaia-backend-1", "gaia-main-20261227:pack", "main-20261227"
VOLUME = Path("/var/lib/docker/volumes/gaia_gaia-keys/_data")
SITE = Path("/etc/nginx/sites-available/iot.modelmarket.dev.moved.conf").resolve()

def log(**row):
    row["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(row), flush=True)

old = rc.api("GET", f"/containers/{NAME}/json")
assert old["State"]["Running"] and locked(VOLUME) and not rc.borrowers(old)
(KIT / "inspect-old.json").write_text(json.dumps(old)); (KIT / "inspect-old.json").chmod(0o600)
site = SITE.read_bytes(); (KIT / "site.before").write_bytes(site)
devices = probe(9320)[0]["devices"]
old_image = rc.api("GET", f"/images/{old['Image']}/json")

primary = rc.create_body(old); rc.rebase(primary, old_image, IMAGE)
bridge = copy.deepcopy(primary)
bridge["Labels"] = {k: v for k, v in bridge["Labels"].items() if not k.startswith(rc.COMPOSE_LABELS)}
bridge["HostConfig"]["PortBindings"] = {"9320/tcp": [{"HostIp": "127.0.0.1", "HostPort": "19320"}]}
bridge["HostConfig"]["RestartPolicy"] = {"Name": "no", "MaximumRetryCount": 0}
for ep in bridge["NetworkingConfig"]["EndpointsConfig"].values():
    ep["Aliases"] = ["gaia-bridge-" + STAMP]
ids = {}
for key, body in (("primary", primary), ("bridge", bridge)):
    ids[key] = rc.api("POST", f"/containers/create?name={NAME}-candidate-{STAMP}-{key}", body)["Id"]
log(staged=ids, old=old["Id"], devices=devices)
incumbent = (old["Id"], old["RestartCount"], old["State"]["StartedAt"])
if "--stage-only" in sys.argv:
    sys.exit(0)
rows = promote(old["Id"], ids["bridge"], ids["primary"], VOLUME, SITE, site, devices,
               legacy=False, event=lambda r: log(transfer=r), incumbent=incumbent)
prev = f"{NAME}-security-prev-{STAMP}"
rc.api("POST", f"/containers/{old['Id']}/rename?name={prev}")
rc.api("POST", f"/containers/{ids['primary']}/rename?name={NAME}")
rc.api("POST", f"/containers/{ids['bridge']}/rename?name={NAME}-bridge-{STAMP}")
kept = rc.detach_from_compose(rc.Run(False), [{"info": old, "name": NAME, "previous": prev}])
log(done=True, previous=prev, kept=kept, health=probe(9320)[0], site_restored=SITE.read_bytes() == site)
