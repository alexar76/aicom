"""scripts/ops/histor-revstudy/monthly.py on two small made-up runs: the second pass list, the packed run, the line."""

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1] / "scripts/ops/histor-revstudy"
pytestmark = pytest.mark.skipif(sys.version_info < (3, 10), reason="analyze.py needs Python 3.10 (zip strict)")
KEYS = ("A", "B", "C", "D", "S", "A2")
ASKED = {"A": "2025-06-18", "B": "2024-11-05", "C": "2025-03-26", "D": "2025-11-25", "S": "2026-07-28", "A2": "2025-06-18"}


def load():
    spec = importlib.util.spec_from_file_location("revstudy_monthly", KIT / "monthly.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tool(name, **more):
    return {"name": name, "description": "d", "inputSchema": {"type": "object"}, **more}


def server(n, other=None, unread=False):
    """One readings row and, when a reading differs, its lists row. `other` names the reading that differs."""
    readings, lists = {}, {}
    for k in KEYS:
        differs = k == other
        if unread:
            readings[k] = {"status": "http-500"}
            break
        readings[k] = {"status": "ok", "negotiated": "2026-07-28" if k == "S" else ASKED[k], "stateless": k == "S",
                       "digest": f"d{n}{'x' if differs else ''}", "extras": f"e{n}", "count": 1, "pages": 1, "ms": 5, "asked": ASKED[k]}
        lists[k] = [tool("t") if differs else tool("t", outputSchema={"type": "object"})]
    row = {"id": f"id{n}", "endpoint": f"https://h{n}.example/mcp", "host": f"h{n}.example", "at": f"2026-12-24T21:00:{n:02d}Z",
           "readings": readings}
    return row, ({"id": row["id"], "endpoint": row["endpoint"], "lists": lists} if other else None)


def write_raw(root, day, servers, image="img:1"):
    raw = root / "runs" / day / "raw"
    (raw / "out").mkdir(parents=True)
    (raw / "out-confirm").mkdir()
    rows = [r for r, _ in servers]
    lists = [x for _, x in servers if x]
    (raw / "targets.tsv").write_text("".join(f"{r['id']}\t{r['endpoint']}\n" for r in rows))
    (raw / "out" / "readings.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    with gzip.open(raw / "out" / "differing.jsonl.gz", "wt") as f:
        f.write("".join(json.dumps(x) + "\n" for x in lists))
    (raw / "image.txt").write_text(image + "\n")
    return raw, rows, lists


def test_second_pass_list_and_the_line(tmp_path, capsys):
    monthly = load()
    servers = [server(0), server(1, other="B"), server(2, other="S"), server(3, unread=True), server(4)]
    raw, rows, lists = write_raw(tmp_path, "2026-12-24", servers)

    assert monthly.main(["confirm-targets", str(raw)]) == 0
    assert (raw / "confirm.tsv").read_text() == "id1\thttps://h1.example/mcp\nid2\thttps://h2.example/mcp\n"
    (raw / "out-confirm" / "readings.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r["id"] in ("id1", "id2")))
    with gzip.open(raw / "out-confirm" / "differing.jsonl.gz", "wt") as f:
        f.write("".join(json.dumps(x) + "\n" for x in lists))

    assert monthly.main(["finish", str(tmp_path), "2026-12-24"]) == 0
    run = tmp_path / "runs" / "2026-12-24"
    assert not raw.exists() and (run / "run" / "readings.jsonl.xz").exists() and (run / "summary.json").exists()
    line = json.loads((tmp_path / "monthly.jsonl").read_text())
    assert (line["servers"], line["first_reading_ok"], line["all_six_ok"], line["by_revision"]) == (5, 4, 4, 2)
    assert line["image"] == "img:1" and "previous" not in line and line["second_pass_same_pattern"] == 2

    # A month later: id1 depends on the revision again, id2 shows one list, id4 is new to the count.
    servers = [server(0), server(1, other="B"), server(2), server(3, unread=True), server(4, other="C")]
    raw, rows, lists = write_raw(tmp_path, "2027-01-24", servers, image="img:2")
    monthly.main(["confirm-targets", str(raw)])
    (raw / "out-confirm" / "readings.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r["id"] in ("id1", "id4")))
    with gzip.open(raw / "out-confirm" / "differing.jsonl.gz", "wt") as f:
        f.write("".join(json.dumps(x) + "\n" for x in lists))
    assert monthly.main(["finish", str(tmp_path), "2027-01-24"]) == 0
    capsys.readouterr()
    second = json.loads((tmp_path / "monthly.jsonl").read_text().splitlines()[1])
    assert second["previous"] == {
        "day": "2026-12-24", "by_revision_then": 2, "of_them_by_revision_now": 1, "with_the_same_pattern": 1,
        "of_them_now": {"by-revision": 1, "same": 1}, "new_now": 1, "new_now_were": {"same": 1}, "read_six_times_in_both": 4}


def test_an_incomplete_run_is_not_packed(tmp_path):
    monthly = load()
    raw, rows, _ = write_raw(tmp_path, "2026-12-24", [server(0), server(1)])
    (raw / "out" / "readings.jsonl").write_text(json.dumps(rows[0]) + "\n")     # one of two targets read
    with pytest.raises(SystemExit, match="not complete"):
        monthly.finish(tmp_path, "2026-12-24")
    assert raw.exists() and not (tmp_path / "monthly.jsonl").exists()
