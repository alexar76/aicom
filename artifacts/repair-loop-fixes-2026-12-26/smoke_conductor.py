"""Run inside the new image without a network: a reviewer's reason goes with every attempt."""
import asyncio, os, tempfile
d = tempfile.mkdtemp()
os.environ.update(SKOPOS_REMEDIATION_DIR=d, SKOPOS_CONDUCTOR_KEY_PATH=d + "/key", SKOPOS_COMPONENT_HOSTS="{}", SKOPOS_REMEDIATION_DRY_RUN="0")
from skopos.remediation import a2a_ingress  # noqa: F401
from skopos.remediation.conductor import Conductor, RemediationConfig
from skopos.remediation.health import FLAG_BRANCH_VERIFIED
from skopos.remediation.jobs import Job, JobState
c = Conductor(RemediationConfig(data_dir=d, conductor_key_path=d + "/c.key", dry_run=False, max_attempts=2))
c._verify_ticket = lambda t: (True, "test")
job = Job(finding_id="mom-1", component="code:web", probe="p", severity="medium", route="auto")
job.result = {"fix_branch": "b-1"}; job.flag(FLAG_BRANCH_VERIFIED); job.transition(JobState.DONE, "verified"); c.store.upsert(job)
assert c.reject_branch("mom-1", "b-1", "connects to the unchecked answer")[0]
seen = []
async def refuse(ticket, previous_failure="", **_):
    seen.append(previous_failure); return {"ok": False, "error": "the patch does not parse"}
c.factory.request_fix = refuse
async def quiet(*a, **k): return None
c.reporter.push_job_async = quiet
c._record_provenance = quiet
asyncio.run(c.handle_ticket({"finding_id": "mom-1", "component": "code:web", "probe": "p", "severity": "medium", "route": "auto"}))
assert len(seen) == 2 and all("connects to the unchecked answer" in s for s in seen), seen
print("SMOKE-OK conductor")
