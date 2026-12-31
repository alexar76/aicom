"""Run on the host against a copy of its tree: a job that ended "already right" is held for the day, a failed one is not."""
import sys
sys.path.insert(0, ".")
from skopos.remediation import autopilot as ap
assert not ap.__file__.startswith("/root/aicom/"), "this is the live tree, not the copy"
p = ap.Autopilot.__new__(ap.Autopilot)
def parked(**job): p._job = lambda _id: job; return p.parked("mom-1")
note = [{"note": "nothing to patch: a.py already does it"}]
assert parked(state="escalated", flags=["already_correct"], history=note) == note[0]["note"]
assert parked(state="escalated", flags=["operator_needed"], history=[{"note": "no budget"}]) == "no budget"
assert parked(state="escalated", flags=["fixer_refused"], history=note) == "" and parked(state="failed", flags=[]) == ""
print("SMOKE-OK autopilot")
