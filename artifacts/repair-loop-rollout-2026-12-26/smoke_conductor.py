"""Run inside the new image without a network: the reader token reads and only reads, a cut-off job starts again."""
import asyncio, os, tempfile
d = tempfile.mkdtemp()
os.environ.update(SKOPOS_REMEDIATION_DIR=d, SKOPOS_CONDUCTOR_KEY_PATH=d + "/key", SKOPOS_REMEDIATION_DRY_RUN="1", SKOPOS_COMPONENT_HOSTS="{}",
                  SKOPOS_READER_TOKEN="r", SKOPOS_A2A_TOKEN="p", SKOPOS_OPERATOR_TOKEN="o", SKOPOS_AGENT_TOKEN="a")
import httpx
from skopos.remediation import a2a_ingress
from skopos.remediation.conductor import NEVER_MERGED, Conductor, RemediationConfig
from skopos.remediation.jobs import Job, JobState
c = Conductor(RemediationConfig.from_env())
job = Job(finding_id="mom-1", component="oracle-family", probe="p", severity="high", route="auto")
job.transition(JobState.FIXING, "left by a dead process"); c.store.upsert(job)
app = a2a_ingress.build_app(c)

async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as h:
        url = "/remediation/jobs/mom-1"
        assert (await h.get(url)).status_code == 403
        assert (await h.get(url, headers={"X-Skopos-Reader": "no"})).status_code == 403
        assert (await h.get(url, headers={"X-Skopos-Reader": "r"})).status_code == 200
        t = {"skill": "remediate", "input": {"ticket": {"finding_id": "mom-1", "component": "oracle-family"}}}
        assert (await h.post("/a2a/tasks", json=t, headers={"X-A2A-Token": "r"})).status_code == 403

    async def fixed(fid, **_):
        return {"finding_id": fid, "fixed": True, "outcome": "fixed", "signature": {}}
    c.momus.retest = fixed
    done = await c.handle_ticket({"finding_id": "mom-1", "component": "oracle-family", "probe": "p", "severity": "high"})
    assert done.state == "done" and any("was cut off" in x["note"] for x in done.history)
asyncio.run(main())
assert "canary" in NEVER_MERGED
print("SMOKE-OK conductor")
