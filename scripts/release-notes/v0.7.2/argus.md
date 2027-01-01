# ARGUS 0.7.2 — WARDEN 0.46.0

Since 0.7.1 (2026-12-27).

```bash
npm install -g @alexar76/argus3@0.7.2
```

**WARDEN 0.46.0** (was 0.45.0). The list of malicious packages inside it is of 31 December 2026 (242,771 packages) and has
Datadog's dataset as its second source; what only that source names is reported and does not stop a server. The static scan
ruleset is the same, 26.

**Correction to 0.7.1.** Its notes said that ARGUS checks the age of a package, withdrawn versions and today's signed list
before a server starts. It does not: only WARDEN's own `scan`, `wrap` and `protect` make those checks. ARGUS compares the launch
line with the list inside the WARDEN package it was installed with.

No other change in behaviour.

Full list: [CHANGELOG.md](https://github.com/alexar76/argus/blob/main/CHANGELOG.md).
