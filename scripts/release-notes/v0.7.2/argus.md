# ARGUS 0.7.2 — WARDEN 0.46.0

Since 0.7.1 (2026-12-27).

Follow the [local npm Quickstart](https://github.com/alexar76/argus#quickstart) with `@alexar76/argus3@0.7.2` once that version is available on npm. Verify signatures before starting the CLI.

**WARDEN 0.46.0** (was 0.45.0). The list of malicious packages inside it is of 31 December 2026 (242,771 packages) and has
Datadog's dataset as its second source; what only that source names is reported and does not stop a server. The static scan
ruleset is the same, 26.

**Dependency fixes.** `mailparser` 3.15.17 removes the `html-to-text` dependency chain that brought affected versions of `domutils` into consumer installs. ARGUS pins `nodemailer` 11.4.1 alongside it. The bundled x402 tree uses `viem` 2.58.19, which requires the patched `ws` 8.23.4 directly.

**Correction to 0.7.1.** Its notes said that ARGUS checks the age of a package, withdrawn versions and today's signed list
before a server starts. It does not: only WARDEN's own `scan`, `wrap` and `protect` make those checks. ARGUS compares the launch
line with the list inside the WARDEN package it was installed with.

Full list: [CHANGELOG.md](https://github.com/alexar76/argus/blob/main/CHANGELOG.md).
