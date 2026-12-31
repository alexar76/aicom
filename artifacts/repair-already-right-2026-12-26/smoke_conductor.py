"""Run inside the new image without a network: "already right" is asked once, goes to a person, and is no failed repair."""
import asyncio, os, tempfile
d = tempfile.mkdtemp()
os.environ.update(SKOPOS_REMEDIATION_DIR=d, SKOPOS_CONDUCTOR_KEY_PATH=d + "/key", SKOPOS_COMPONENT_HOSTS="{}", SKOPOS_REMEDIATION_DRY_RUN="0")
from skopos.remediation import a2a_ingress  # noqa: F401  the service itself imports
from skopos.remediation.conductor import Conductor, RemediationConfig
c = Conductor(RemediationConfig(data_dir=d, conductor_key_path=d + "/c.key", dry_run=False, max_attempts=2))
c._verify_ticket = lambda t: (True, "test")
asked, built = [], []
async def quiet(*a, **k): return None
c.reporter.push_job_async = quiet
c._record_provenance = quiet
async def build(*a, **k): built.append(1); return False
c._push_and_build = build
def run(fid, answer):
    async def fix(ticket, **_): asked.append(fid); return answer
    c.factory.request_fix = fix
    return asyncio.run(c.handle_ticket({"finding_id": fid, "component": "praxis", "probe": "p", "severity": "medium", "route": "auto"}))
job = run("mom-1", {"ok": False, "config_error": False, "code": "already_correct", "error": "a.py already does it"})
assert asked == ["mom-1"] and not built and job.state == "escalated", (asked, built, job.state)
assert "already_correct" in job.flags and "fixer_refused" not in job.flags, job.flags
assert "nothing to patch: a.py already does it" in job.history[-1]["note"], job.history[-1]
assert c.health.consecutive_failures("praxis") == 0
job = run("mom-2", {"ok": False, "error": "the patch does not parse"})      # an ordinary refusal is still tried again
assert asked.count("mom-2") == 2 and "already_correct" not in job.flags, (asked, job.flags)
print("SMOKE-OK conductor")
