"""Run inside the new image without a network: separate monthly accounts, and the old spent account blocks nobody."""
import os, tempfile
os.environ["AIFACTORY_DATA_ROOT"] = tempfile.mkdtemp()
import web.backend.remediation_service  # noqa: F401  the service itself imports
from core import pipeline_cost_guard as guard
from web.backend.services import remediation_fix as rf
guard.record_product_llm_spend("__remediation__", 5.0002)
hub, drill = rf.assert_within_budget("hub"), rf.assert_within_budget("praxis")
assert hub != drill and hub.startswith("__remediation__20")
guard.record_product_llm_spend(drill, 1.0)
for who, blocked in (("canary", True), ("praxis", True), ("gaia", False)):
    try:
        rf.assert_within_budget(who); got = False
    except guard.PipelineCostBudgetExceeded:
        got = True
    assert got is blocked, who
cap = guard.check_product_budget(hub)[2]
assert 0 < cap <= 5, cap
print("SMOKE-OK fixer, cap", cap)
