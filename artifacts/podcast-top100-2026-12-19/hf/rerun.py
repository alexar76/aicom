"""Re-read the original chart through the deployed paginated calculator."""
import concurrent.futures
import json
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

old = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
out.mkdir(exist_ok=True)
endpoint = "http://127.0.0.1:9471/services/podcast-catalogue/feed?id="
def measure(row):
    path = out / (str(row["rank"]) + ".json")
    if path.exists():
        return json.loads(path.read_text())
    result = {k: row[k] for k in ("rank", "id", "chart_name", "artist", "genre", "apple_episodes")}
    result["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for attempt in range(2):
        try:
            with urllib.request.urlopen(endpoint + row["id"], timeout=32) as resp:
                data = json.load(resp)
            assert data["id"] == int(row["id"]) and data["pages"] >= 1
            result["feed"] = data
            result.pop("error", None)
            break
        except urllib.error.HTTPError as e:
            result["error"] = f"{e.code} {e.read().decode(errors='replace')[:240]}"
            if "busy" not in result["error"] and e.code == 422 and ("larger than" in result["error"] or "unknown podcast" in result["error"]):
                break
        except Exception as e:
            result["error"] = type(e).__name__
        if attempt == 0:
            time.sleep(2)
    result["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path.write_text(json.dumps(result, ensure_ascii=False))
    f = result.get("feed", {})
    print(row["rank"], row["chart_name"], f.get("episodes"), f.get("pages"), f.get("duplicates"), result.get("error", ""), flush=True)
    time.sleep(0.65)
    return result

# Use two of the service's four feed workers and allow room for ordinary visitors.
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    rows = list(pool.map(measure, old["rows"]))
assert len(rows) == 100
doc = {"chart": old["chart"], "cohort_measured_at": old["measured_at"],
       "started_at": min(r["started_at"] for r in rows),
       "measured_at": max(r["finished_at"] for r in rows),
       "calculator": "deployed linked-page calculator, six-hour cache; Apple count retained from original cohort",
       "rows": rows}
(out / "results.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
