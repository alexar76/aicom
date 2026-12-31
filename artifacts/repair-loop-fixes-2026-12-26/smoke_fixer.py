"""Run inside the new image without a network: the faults of the November patches are refused, good code is not."""
import os, tempfile
os.environ["AIFACTORY_DATA_ROOT"] = tempfile.mkdtemp()
import web.backend.remediation_service  # noqa: F401  the service itself imports
from web.backend.services import remediation_code_guides as g, remediation_fix as rf
from web.backend.services.remediation_patch_checks import new_stdlib_mistakes
good = "from urllib.parse import urlsplit, urlunsplit\ndef f(u):\n    p = urlsplit(u)\n    return urlunsplit((p.scheme, p.netloc, p.path, p.query, ''))\n"
bad = good.replace("p.query, ''", "p.params, p.query, ''")
assert not new_stdlib_mistakes({"a.py": good}, {"a.py": good + "x = 1\n"})
said = new_stdlib_mistakes({"a.py": good}, {"a.py": bad}); assert "params" in said, said
star = "from .helpers import *\ndef f():\n    return helper(__file__)\n"
assert not rf.first_unbound_name({"a.py": star}, {"a.py": star + "y = 2\n"})
assert "aimarket_hub" in g.GUIDES["VX-918-CHECK-THEN-CONNECT"]["helpers"]
from web.backend.services.remediation_patch_checks import dropped_call_parts
call = "def f(u):\n    return get(u + '/ai-market/v2/search', headers={'X-Payment-Channel': '1'})\n"
assert "'/ai-market/v2/search' is gone" in dropped_call_parts({"a.py": call}, {"a.py": call.replace(" + '/ai-market/v2/search'", "")})
assert not dropped_call_parts({"a.py": call}, {"a.py": call.replace("get(", "fetch(")})
from llm.router import LLMRouter
r = LLMRouter("/kit/model_providers.yaml")
assert (r._select_provider("code_generation"), r._next_failover("code_generation", "deepseek_api", {"deepseek_api"})) == ("deepseek_api", "openrouter")
assert r._get_model_for_role("deepseek_api", "heavy") == "deepseek-flash" and r._get_model_for_role("openrouter", "light") == "qwen/qwen4-max"
print("SMOKE-OK fixer")
