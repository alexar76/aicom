"""Run inside the new image without a network: "already right" is accepted when it is shown, and only then."""
import json, os, tempfile
os.environ["AIFACTORY_DATA_ROOT"] = tempfile.mkdtemp()
import web.backend.remediation_service  # noqa: F401  the service itself imports
from web.backend.services import remediation_fix as rf
src = '"""Signs the shared form."""\ndef payload(m):\n    # signs the canonical form of it\n    return signer().manifest_canonical(m)\n'
def said(quote, component="praxis", files=None, file="a.py"):
    reply = json.dumps({"summary": "already signs it", "files": files or {}, "already_correct": {"file": file, "quote": quote}})
    try: rf.refuse_if_already_correct(reply, {"finding_id": "m", "component": component}, {"a.py": src})
    except rf.FixRefused as e: return e.code, e.reason
    return None, ""
line = "    return signer().manifest_canonical(m)"
code, why = said(line); assert code == "already_correct" and "MOMUS has not checked it" in why, (code, why)
for bad in ("    # signs the canonical form of it", "    return signer().something_else_entirely(m)", ""):
    code, why = said(bad); assert code == "" and why, (bad, code, why)
assert said(line, file="b.py")[0] == ""
assert said(line, files={"a.py": src})[0] is None       # a patch that comes with the claim is judged as a patch
for comp, seen in (("praxis", "RUNNING service"), ("code:web", "earlier state of this source")):
    prompt = rf.build_prompt({"finding_id": "m", "component": comp}, {"a.py": src}); assert seen in prompt and "already_correct" in prompt
from web.backend.services.remediation_patch_checks import dropped_call_parts, new_stdlib_mistakes  # the checks of the last roll stay
assert dropped_call_parts({"a.py": "def f(u):\n    return get(u + '/v2/search')\n"}, {"a.py": "def f(u):\n    return get(u)\n"})
print("SMOKE-OK fixer")
