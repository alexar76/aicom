"""smoke.py — hub 3.28.1, offline, from stdin in the image (or a venv's python). Prints SMOKE-OK on success.

Two listed sellers with the same fresh vet402 record on one route each; only the first agreed to outside records. A search
with a 30-day floor must keep the first seller's route with its record and leave the second seller's out as
seller_not_agreed, also with the include flags; the reader must read only the first; withdrawing the agreement must take
the route out and delete its record. On 3.28.0 the names this needs do not exist, so the smoke fails there.
"""
import asyncio
import os
import tempfile
import time

os.environ["AIMARKET_OBSERVED_DELIVERY_FLOOR"] = "1"

import aimarket_hub
from aimarket_hub import observed_sellers as obs
from aimarket_hub.database import HubDatabase

assert aimarket_hub.__version__ == "3.28.1", aimarket_hub.__version__

NOW = time.time()
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))
BASE, PAY = "eip155:8453", "0x" + "1" * 40
A, B = "https://agreed.example", "https://declined.example"
db = HubDatabase(os.path.join(tempfile.mkdtemp(), "hub.db"))
db.upsert_observed_seller(A, consent={"by": "a", "at": "2026-12-27", obs.DELIVERY_RECORD_CONSENT: {"by": "a", "at": "2026-12-27"}})
db.upsert_observed_seller(B, consent={"by": "b", "at": "2026-12-27"})
record = {
    "not_in_catalog": False, "rules_version": "smoke", "network": BASE,
    "evidence_age": {"last_paid_test_at": iso(NOW - 86400), "last_delivered_at": iso(NOW - 86400)},
    "delivery": {"paid_attempts": 2, "delivered": 2, "window_days": 30},
    "verified_pay_to_by_network": [{"network": BASE, "pay_to": PAY}],
}
routes = []
for origin in (A, B):
    url = origin + "/x"
    db.save_observed_delivery_record(url, "GET", record=record, read_at=iso(NOW - 60), read_failed=False, rules_version="smoke")
    routes.append({"url": url, "method": "GET", "seller": origin, "network": BASE, "pay_to": PAY})

for flags in ({}, {"include_no_paid_test": True, "include_record_not_read": True}):
    kept, excluded = obs.apply_delivery_floor(routes, obs.parse_delivery_floor_params(max_age_days=30, **flags), db, now=NOW)
    assert [r["url"] for r in kept] == [A + "/x"], kept
    assert kept[0]["delivery_record"]["state"] == "meets_floor", kept[0]["delivery_record"]
    assert excluded[obs.SELLER_NOT_AGREED] == 1, excluded

asked = []


async def request(method, url, headers, max_bytes, json_body):
    asked.append(url)
    return {"status": 200, "json": {"not_in_catalog": True, "rules_version": "r"}, "headers": {}}


summary = asyncio.run(obs.refresh_delivery_records_due(db, request=request, now=NOW + 7 * 3600, routes=routes))
assert len(asked) == 1 and "agreed.example" in asked[0] and summary[obs.SELLER_NOT_AGREED] == 1, (asked, summary)
assert db.get_observed_delivery_record(B + "/x", "GET") is None

assert obs.public_consent(db.get_observed_seller(B)["consent"])["delivery_record"] == {"recorded": False, "at": ""}
consent = dict(db.get_observed_seller(A)["consent"]); consent.pop(obs.DELIVERY_RECORD_CONSENT)
db.set_observed_seller_consent(A, consent); db.delete_observed_delivery_records_for(A)
kept, excluded = obs.apply_delivery_floor(routes, obs.parse_delivery_floor_params(max_age_days=30), db, now=NOW)
assert kept == [] and excluded[obs.SELLER_NOT_AGREED] == 2, (kept, excluded)
assert db.get_observed_delivery_record(A + "/x", "GET") is None

from aimarket_hub.hub_routes import federation  # noqa: E402

src = open(federation.__file__).read()
assert '"/federation/observed-sellers/delivery-record"' in src
print("SMOKE-OK 3.28.1 consent: agreed kept, declined left out, reader skips declined, withdrawal deletes")
