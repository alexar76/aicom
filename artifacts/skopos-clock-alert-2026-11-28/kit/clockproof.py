"""Read-only: the live SKOPOS export through the installed alerter's own probe. No state, nothing sent."""
import os, sys
sys.path.insert(0, "/usr/local/lib/aicom-alert")
import ecosystem_alert as alert
url = os.environ.get("AICOM_ALERT_SKOPOS_URL", alert.DEFAULT_SKOPOS_EXPORT)
tok = os.environ["AICOM_ALERT_SKOPOS_TOKEN"]
for limit in (alert.CLOCK_SKEW_MAX_S, 0):
    alert.CLOCK_SKEW_MAX_S = limit
    rows = [c for c in alert.probe_fleet(url, tok) if c.name.startswith("host_clock[")]
    print(f"--- limit {limit} s: {sum(c.ok for c in rows)} of {len(rows)} ok")
    for c in rows:
        print(f"  {'ok  ' if c.ok else 'PAGE'} {c.name:<34} {c.detail}")
broke, fixed, why = alert._RU["host_clock"]
print("--- the page would read:", broke.format(t="histor-vps"), "|", why[:80])
