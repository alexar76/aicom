"""Probe the real invoke input guard with synthetic values only. No network."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "aimarket-hub"))
from aimarket_hub.supply_security import SupplySecurity, SupplySecurityPolicy

security = SimpleNamespace(policy=SupplySecurityPolicy())
examples = {
    "top_level": {"api_key": "FIXTURE-ONLY"},
    "nested_object": {"document": {"api_key": "FIXTURE-ONLY"}},
    "nested_array": {"records": [{"password": "FIXTURE-ONLY"}]},
    "arbitrary_text": {"text": "FIXTURE-ONLY"},
}
observed = {}
for name, value in examples.items():
    try:
        result = SupplySecurity.sanitize_input(security, value)
        observed[name] = True
        print(json.dumps({"case": name, "accepted": True, "unchanged": result == value}))
    except ValueError as exc:
        observed[name] = False
        print(json.dumps({"case": name, "accepted": False, "reason": str(exc)}))
assert observed == {"top_level": False, "nested_object": True, "nested_array": True, "arbitrary_text": True}
