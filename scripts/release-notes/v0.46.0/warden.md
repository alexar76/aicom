# WARDEN 0.46.0

```bash
npx -y @aimarket/warden@0.46.0 scan
```

No MCP client set up yet? See a scan first:

```bash
npx -y @aimarket/warden@0.46.0 scan --demo
```

**A second source of known malware.** WARDEN downloads a signed list of malicious packages that is rebuilt every hour. OpenSSF's
records block, as before. Datadog's malicious-software-packages-dataset now adds 3,793 npm and 439 PyPI packages and
releases that OpenSSF does not have. A match there is reported and blocks nothing: `high` when Datadog names the very
release you start, `medium` when it marks a whole package. `protect` and `wrap` do not move a server to a release Datadog
names. Earlier versions skip these lines.

**A broken source no longer looks like a clean one.** WARDEN refuses a signed list that has lost a fifth of OpenSSF's packages in
npm or PyPI, and says when a source is missing from the list in use.

**The first scan leads somewhere.** With no client config on the machine, `scan` lists every place it looked in and offers
`scan --demo`: three example servers that ship with the package, one honest, one poisoned, one that cannot start. The demo reads
nothing of yours.

**The review of a changed tool list says what an SDK wrote.** The same package version can serve another tool list after a new
install, because its SDK is newer. The review marks those parts, such as a title made from the tool's name. It marks and
never approves; new text and constraints stay for the reviewer.

The Open WebUI test stack moved out of the package; the gateway, adapters and setup guide stay. 0.45.2 was not published.
Upgrading needs no change of configuration or lock file.
