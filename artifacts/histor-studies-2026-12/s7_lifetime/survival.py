#!/usr/bin/env python3
"""Study 7: Kaplan-Meier survival of remote MCP endpoints, from s7_life (lifetime.sql).

Time zero = an endpoint's first successful reading (first_ok). Event = "gone": no successful reading in the last
14 days although read at least 3 times there; the event time is last_ok (a lower bound for the death). Censored =
alive (answered in the last 14 days; censored at the start of those 14 days, because a death after that moment
could not yet be told from a pause and so is never counted), unknown (not read enough lately; censored at
last_ok), and endpoints whose current status is robots-disallowed or robots-unreachable (they closed to crawlers,
which says nothing about whether they still run; censored at last_ok). The three hosts that each serve
over 1,000 endpoints from one catalogue (study 3) are left out: they would weigh as 5,594 independent servers.

Writes survival.json: the curve by day, counts, the median lifetime of the gone ones, and the curve for the cohort
first listed from 1 October (so that age 0 is close to the server's birth).
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import psycopg

SNAP = datetime(2026, 12, 14, 14, 2, tzinfo=timezone.utc)
TAIL = datetime(2026, 11, 30, 14, 2, tzinfo=timezone.utc)  # start of the last 14 days


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def km(rows):
    """rows: (duration_days, event_bool). Returns [(day, survival)] at each event day."""
    rows = sorted(rows)
    at_risk = len(rows)
    s = 1.0
    curve = [(0, 1.0)]
    i = 0
    while i < len(rows):
        d = rows[i][0]
        events = censored = 0
        while i < len(rows) and rows[i][0] == d:
            events += rows[i][1]
            censored += not rows[i][1]
            i += 1
        if events:
            s *= 1 - events / at_risk
            curve.append((d, round(s, 4)))
        at_risk -= events + censored
    return curve


def survival_at(curve, day):
    v = 1.0
    for d, s in curve:
        if d <= day:
            v = s
    return v


def main():
    with psycopg.connect("dbname=histor_research") as conn:
        rows = conn.execute("""SELECT state, last_status, host, first_listed, first_ok, last_ok FROM s7_life
                               WHERE first_ok IS NOT NULL AND host NOT IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')""").fetchall()
    data, cohort = [], []
    counts = {"answered_once": len(rows), "gone": 0, "alive": 0, "censored_robots": 0, "unknown": 0}
    gone_days = []
    for state, last_status, host, first_listed, first_ok, last_ok in rows:
        f, l = ts(first_ok), ts(last_ok)
        robots = last_status in ("robots-disallowed", "robots-unreachable")
        if state == "alive":
            dur, ev = max(0, (TAIL - f).days), False
            counts["alive"] += 1
        elif state == "gone" and not robots:
            dur, ev = (l - f).days, True
            counts["gone"] += 1
            gone_days.append(dur)
        elif robots and state == "gone":
            dur, ev = (l - f).days, False
            counts["censored_robots"] += 1
        else:
            dur, ev = (l - f).days, False
            counts["unknown"] += 1
        data.append((dur, ev))
        if first_listed >= "2026-10-01":
            cohort.append((dur, ev))
    curve = km(data)
    cohort_curve = km(cohort)
    gone_days.sort()
    out = {
        "snapshot": SNAP.isoformat(), "counts": counts,
        "gone_lifetime_days_median": gone_days[len(gone_days) // 2] if gone_days else None,
        "gone_within_1_day": sum(1 for d in gone_days if d < 1),
        "gone_within_7_days": sum(1 for d in gone_days if d < 7),
        "survival_all": {d: survival_at(curve, d) for d in (7, 14, 30, 45, 60, 67)},
        "survival_cohort_from_oct1": {d: survival_at(cohort_curve, d) for d in (7, 14, 30, 45, 60)},
        "cohort_size": len(cohort), "cohort_gone": sum(1 for _, e in cohort if e),
        "curve_all": curve, "curve_cohort": cohort_curve,
    }
    Path(__file__).with_name("survival.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if not k.startswith("curve")}, indent=1))


if __name__ == "__main__":
    main()
