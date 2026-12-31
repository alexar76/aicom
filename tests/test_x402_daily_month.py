"""scripts/ops/x402-daily/month.py: the counting rules of the period report, on two made-up days."""

import importlib.util
import json
import lzma
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "x402_daily_month", Path(__file__).resolve().parents[1] / "scripts/ops/x402-daily/month.py")
month = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(month)


def write_day(root: Path, day: str, rows: list[tuple]) -> None:
    folder = root / "days" / day
    folder.mkdir(parents=True)
    with lzma.open(folder / "transfers.jsonl.xz", "wt") as stream:
        for n, (payer, payee, usd) in enumerate(rows):
            stream.write(json.dumps({"payer": payer, "payee": payee, "units": int(usd * 1e6), "block": n, "tx": f"0x{n:x}", "log": 0}) + "\n")
        # the first log once more: a range read twice must not count twice
        payer, payee, usd = rows[0]
        stream.write(json.dumps({"payer": payer, "payee": payee, "units": int(usd * 1e6), "block": 0, "tx": "0x0", "log": 0}) + "\n")


def test_period_rules(tmp_path, capsys):
    sellers = [f"s{i}" for i in range(12)]
    day1 = [("a", "big", 0.01)] * 1 + [(f"once{i}", "big", 0.01) for i in range(40)]      # the period's largest seller
    day1 += [("a", "s0", 0.5), ("b", "s0", 0.5), ("b", "s1", 2.0)]
    day1 += [("scanner", s, 0.001) for s in sellers[:10]]                                   # wide: ten sellers in one day
    day1 += [("whale", "s2", 500.0), ("s3", "s3", 1.0)]                                     # over $100; a self-transfer
    day2 = [("a", "big", 0.01), ("a", "s0", 0.5), ("c", "s1", 1.0), ("scanner", "s5", 0.001)]
    write_day(tmp_path, "2026-12-01", day1)
    write_day(tmp_path, "2026-12-02", day2)
    (tmp_path / "days" / "2026-12-03").mkdir()                                              # a day that never finished

    assert month.main([str(tmp_path), "--out", str(tmp_path / "month.json")]) == 0
    out = json.loads((tmp_path / "month.json").read_text())
    capsys.readouterr()

    assert out["days"] == ["2026-12-01", "2026-12-02"]
    assert out["largest_seller_of_the_period"]["seller"] == month.name("big")
    d1, d2 = out["per_day"]["2026-12-01"], out["per_day"]["2026-12-02"]
    assert d1["transfers"] == 41 + 3 + 10                      # no whale, no self-transfer, the repeated log once
    assert d1["without_the_periods_largest_seller"]["transfers"] == 13
    assert d1["wide_payers"] == 1
    assert d1["sellers_paid"] == 11                            # big and s0..s9
    assert d1["sellers_paid_by_someone_not_wide"] == 3         # big, s0, s1
    assert d1["largest_seller_of_the_day"]["transfers"] == 41
    assert d2["transfers"] == 4 and d2["wide_payers"] == 0     # the scanner paid one seller that day
    across = out["across_days"]
    assert across["sellers_paid_on_every_day"] == 4            # big, s0, s1, s5
    assert across["payers_on_every_day"] == 2                  # a and the scanner
    assert across["pairs_not_wide_by_days_seen"]["2"] == 2     # a-big and a-s0
    assert across["sellers_with_a_pair_seen_on_two_days_or_more"] == 2
