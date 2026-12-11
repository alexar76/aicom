"""Minute-close event study and time-ordered forecasts; timestamps denote candle opens."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from carry import ASSETS, MONTHS
from sources import TICKERS, gdelt_counts

HERE = Path(__file__).resolve().parent
SPLIT = pd.Timestamp("2026-09-01", tz="UTC")
END = pd.Timestamp("2026-12-01", tz="UTC")
BEGIN = pd.Timestamp("2026-06-01", tz="UTC")
CPI = ["06-10", "07-14", "08-12", "09-11", "10-14", "11-10"]
FOMC = ["06-17", "07-29", "09-16", "10-28"]
NY = "America/New_York"


def external_inputs(cache):
    rows = []

    def add(name, t, x, group=""):
        if BEGIN <= t < END and np.isfinite(x):
            rows.append((name, t, float(x), group))

    for symbol in TICKERS:
        chart = json.loads((cache / f"{symbol}.json").read_text())["chart"]["result"][0]
        closes = pd.Series(
            chart["indicators"]["quote"][0]["close"],
            index=pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(NY).normalize(),
        )
        values = closes if symbol == "^VIX" else np.log(closes).diff().abs()
        for d, x in values.items():
            add(symbol, (d + pd.DateOffset(hours=17)).tz_convert("UTC"), x)

    def delayed(d):
        return pd.Timestamp(str(d)[:10], tz="UTC") + pd.Timedelta(days=2)

    for name in ("gas", "utilization"):
        table = pd.read_csv(cache / f"{name}.csv")
        for day, x in zip(pd.to_datetime(table.iloc[:, 1], unit="s", utc=True), table.iloc[:, 2], strict=True):
            add(name, delayed(day), x / 1e9 if name == "gas" else x)
    for r in json.loads((cache / "network.json").read_text())["data"]:
        add(r["asset"] + "_tx", delayed(r["time"]), float(r["TxCnt"]))
    blocks = sorted(cache.glob("*.header.json"))
    assert len(blocks) == 183
    for p in blocks:
        b = json.loads(p.read_text())
        t = pd.Timestamp(p.name[:10], tz="UTC") + pd.Timedelta(hours=14)
        assert (
            t - pd.Timedelta(minutes=10)
            < pd.Timestamp(int(b["timestamp"]), unit="s", tz="UTC")
            <= t - pd.Timedelta(minutes=5)
        )
        add("eth_block_base_fee", t, int(b["base_fee_per_gas"]) / 1e9)
        add("eth_block_utilization", t, int(b["gas_used"]) / int(b["gas_limit"]))
    for p in sorted(cache.glob("????????140000.zip")):
        n, total = gdelt_counts(p)
        if total:
            add("conflict_share", pd.Timestamp(p.stem[:8], tz="UTC") + pd.Timedelta(hours=15), n / total)

    def group_times(name, release_entries):
        starts = pd.DatetimeIndex([t for _, t in release_entries]).sort_values()
        for key, t in release_entries:
            # Controls use the same local weekday, local clock and calendar month as each event.
            local = t.tz_convert(NY)
            for d in pd.date_range(local.normalize().replace(day=1), periods=31, freq="D"):
                if d.month != local.month or d.weekday() != local.weekday():
                    continue
                when = (d + pd.DateOffset(hours=local.hour, minutes=local.minute)).tz_convert("UTC")
                active = int(when == t)
                if active or (np.abs(starts - when) >= pd.Timedelta(minutes=60)).all():
                    add(name, when, active, key)

    for name, dates, clock in [("CPI", CPI, "08:30"), ("FOMC", FOMC, "14:00")]:
        group_times(name, [(d, pd.Timestamp(f"2026-{d} {clock}", tz=NY).tz_convert("UTC")) for d in dates])
    ids = []
    for r in json.loads((cache / "coinbase.json").read_text())["incidents"]:
        stamps = [
            max(pd.Timestamp(u["created_at"]), pd.Timestamp(u["display_at"]))
            for u in r["incident_updates"]
            if u.get("created_at") and u.get("display_at")
        ]
        if not stamps:
            continue
        t = min(stamps).tz_convert("UTC").ceil("min") + pd.Timedelta(minutes=5)
        if BEGIN <= t < END:
            ids.append((r["id"], t))
    group_times("Coinbase", ids)
    return pd.DataFrame(rows, columns=["factor", "time", "x", "event_id"]).sort_values(["factor", "time", "event_id"])


def crypto(spot, a):
    manifest = json.loads((HERE.parent / "crypto-lead-2026-12-10/summary.json").read_text())["sha256"]
    months = []
    for m in MONTHS:
        path = spot / f"{a}USDT-1m-{m}.zip"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[f"{a}USDT-{m}"]
        months.append(pd.read_csv(path, header=None, usecols=[0, 4, 7]))
    f = pd.concat(months)
    f.index = pd.to_datetime(f[0], unit="us", utc=True)
    assert f.index.equals(pd.date_range(BEGIN, END, inclusive="left", freq="min"))
    assert f[[4, 7]].notna().all().all() and f[4].gt(0).all()
    log = np.log(f[4])
    rv = log.diff().pow(2).rolling(60).sum().pow(0.5) * 100
    return pd.DataFrame(
        {
            "last_rv": rv.shift(1),
            "next_rv": rv.shift(-59),
            "return": log.shift(-59) - log.shift(1),
            "turnover": f[7].rolling(5).sum().shift(1) / (f[7].rolling(60).sum().shift(6) / 12),
            "last_abs_move": log.diff(5).abs().shift(1),
        }
    )


def improvement(f, events_only=False):
    train = f.index < SPLIT
    if train.sum() < 12 or (~train).sum() < 12 or f.loc[train, "x"].nunique() < 2:
        return np.nan
    y = np.log(f.next_rv.to_numpy())
    base = np.column_stack([np.ones(len(f)), np.log(f.last_rv)])
    aug = np.column_stack([base, f.x])
    errors = []
    test = ~train
    if events_only:
        test = test & f.x.eq(1).to_numpy()
    for mat in [base, aug]:
        beta = np.linalg.lstsq(mat[train], y[train], rcond=None)[0]
        errors.append(np.abs(y[test] - mat[test] @ beta).mean())
    return 100 * (1 - errors[1] / errors[0])


def association(frame, method):
    return frame.x.corr(frame.next_rv, method=method) if frame.x.nunique() > 1 else np.nan


def study(spot, inputs):
    result = []
    event_rows = []
    calendar_rows = []
    btc = crypto(spot, "BTC")
    for a in ASSETS:
        asset = btc if a == "BTC" else crypto(spot, a)
        hourly = asset.loc[asset.index.minute == 0]
        all_inputs = [(name, group.set_index("time")) for name, group in inputs.groupby("factor")]
        for name, x in [
            ("own_rv", hourly.last_rv),
            ("btc_rv", btc.last_rv.reindex(hourly.index)),
            ("btc_abs_move", btc.last_abs_move.reindex(hourly.index)),
            ("turnover", hourly.turnover),
        ]:
            all_inputs.append((name, x.to_frame("x")))
        for name, hour, minute in [("CPI", 8, 30), ("FOMC", 14, 0)]:
            # One forecast per weekday at the release clock throughout the period,
            # including days on which the calendar had no scheduled release.
            times = pd.date_range("2026-06-01", "2026-11-30", freq="B", tz=NY) + pd.DateOffset(
                hours=hour, minutes=minute
            )
            times = times.tz_convert("UTC")
            f = asset.loc[times, ["last_rv", "next_rv"]].copy()
            event_times = inputs.loc[(inputs.factor == name) & (inputs.x == 1), "time"]
            f["x"] = f.index.isin(event_times).astype(int)
            calendar_rows.append(
                {
                    "asset": a,
                    "factor": name,
                    "early_events": int(f.loc[f.index < SPLIT, "x"].sum()),
                    "late_events": int(f.loc[f.index >= SPLIT, "x"].sum()),
                    "test_weekdays": int((f.index >= SPLIT).sum()),
                    "all_mae_gain_pct": improvement(f),
                    "event_mae_gain_pct": improvement(f, events_only=True),
                }
            )
        for name, group in all_inputs:
            f = (
                group.join(asset[["last_rv", "next_rv", "return"]])
                .replace([np.inf, -np.inf], np.nan)
                .dropna(subset=["x", "next_rv", "last_rv", "return"])
            )
            grouped = name in {"CPI", "FOMC", "Coinbase"}
            if grouped:
                counts = f.groupby("event_id").x.agg(["sum", "count"])
                valid = counts.index[(counts["sum"] == 1) & (counts["count"] > 1)]
                f = f[f.event_id.isin(valid)]
                for eid, w in f.groupby("event_id"):
                    ev = w[w.x == 1].iloc[0]
                    ctrl = w[w.x == 0]
                    event_rows.append(
                        {
                            "asset": a,
                            "factor": name,
                            "event_id": eid,
                            "time": ev.name,
                            "rv": ev.next_rv,
                            "control_rv": ctrl.next_rv.median(),
                            "controls": len(ctrl),
                            "ret": ev["return"],
                        }
                    )
            corr = "pearson" if grouped else "spearman"

            result.append(
                {
                    "asset": a,
                    "factor": name,
                    "n": len(f),
                    "method": corr,
                    "r": association(f, corr),
                    "r_early": association(f.loc[f.index < SPLIT], corr),
                    "r_late": association(f.loc[f.index >= SPLIT], corr),
                    "mae_gain_pct": improvement(f)
                    if not grouped and name != "own_rv" and not (a == "BTC" and name == "btc_rv")
                    else np.nan,
                }
            )
    return pd.DataFrame(result), pd.DataFrame(event_rows), pd.DataFrame(calendar_rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("spot", type=Path)
    p.add_argument("--freeze-inputs-from", type=Path)
    args = p.parse_args()
    file = HERE / "factor_inputs.csv"
    if args.freeze_inputs_from:
        external_inputs(args.freeze_inputs_from).to_csv(file, index=False)
    frozen = pd.read_csv(file, parse_dates=["time"], keep_default_na=False)
    summary, events, calendar = study(args.spot, frozen)
    summary.to_csv(HERE / "correlations.csv", index=False)
    events.to_csv(HERE / "events.csv", index=False)
    calendar.to_csv(HERE / "calendar_test.csv", index=False)
    print(summary.pivot(index="factor", columns="asset", values="r").round(2).to_string())
    print(summary.pivot(index="factor", columns="asset", values="mae_gain_pct").round(2).to_string())
