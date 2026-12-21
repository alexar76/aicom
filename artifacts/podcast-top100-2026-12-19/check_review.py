"""Offline cross-check of the 19 December run and the 21 December follow-up."""
import json
import math
import statistics
from pathlib import Path

here = Path(__file__).resolve().parent
post = here.parents[1] / "modelmarket-blog/posts/what-would-it-cost-to-transcribe-the-top-100-podcasts"
assert (post / "data.json").read_bytes() == (here / "results-2026-12-19.json").read_bytes()
data = json.loads((post / "data.json").read_text())
review = json.loads((post / "access-review.json").read_text())
body = (post / "body.md").read_text()
assert review["measured_at"] == data["measured_at"]
assert body.split("```python\n")[1].split("```")[0].strip() == (post / "example.py").read_text().strip()
rows = {r["id"]: r for r in data["rows"] if "feed" in r}
assert len(rows) == 95
low = {k for k, r in rows.items() if 10 * r["feed"]["episodes"] < 9 * r["apple_episodes"]}
assert len(low) == len(review["rows"]) == 26
assert {r["apple_id"] for r in review["rows"]} == low
assert sum(r["group"].startswith("Archive or full") for r in review["rows"]) == 6
for item in review["rows"]:
    source = rows[item["apple_id"]]
    feed, check = source["feed"], item["follow_up"]
    assert item["rank"] == source["rank"] and item["show"] == source["chart_name"]
    assert item["original"] == dict(rss_items=feed["episodes"], apple_trackCount=source["apple_episodes"],
                                   first=feed["first"], last=feed["last"])
    assert body.count(f'[{item["show"]}]({item["apple_us"]})** ({feed["episodes"]:,} / {source["apple_episodes"]:,})') == 1
    assert all(url in body for url in item["other_sources"])
    assert sum(check["items_by_year"].values()) == check["first_page_dated_items"]
    assert 0 <= check["apple_sample_without_free_version"] <= check["apple_sample_size"] <= 25
    if check["pagination"]:
        assert check["pagination"][0]["items"] == check["first_page_dated_items"]
        counts = [p["additional_guids"] for p in check["pagination"]]
        assert (len(counts), sum(counts)) == {5: (2, 1274), 62: (7, 1171)}[item["rank"]]

def totals(keys):
    feeds = [rows[k]["feed"] for k in keys]
    cents = sum(math.ceil(f["seconds"] / 60 * 0.2) for f in feeds)
    assert cents == sum(round(f["card_usd"] * 100) for f in feeds)
    return (sum(f["episodes"] for f in feeds), sum(f["with_length"] for f in feeds),
            round(sum(f["seconds"] for f in feeds) / 3600), cents, sum(round(f["x402_usd"] * 100) for f in feeds))

assert totals(rows) == (85021, 84979, 90123, 1081521, 1124728)
assert totals(low) == (10898, 10898, 7560, 90733, 96127)
assert totals(rows.keys() - low) == (74123, 74081, 82563, 990788, 1028601)
assert statistics.median(r["feed"]["card_usd"] for r in rows.values()) == 61.41
print("95 first pages, 26 reviews, 2 paginated feeds, figures and quotes verified")
