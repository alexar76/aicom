# WARDEN 0.46.1

```bash
npx -y @aimarket/warden@0.46.1 scan
```

**A sample file in a tool's schema is no longer read as an order.** Since 0.45.0 WARDEN reads the line breaks inside schema strings as
spaces. That turned two honest examples into blocks: `COPY .env /app/.env` in the sample Dockerfile of a Dockerfile auditor, and
`PrivateKey = <key>` in the sample file of a WireGuard auditor. On 16,000 tool sets from HISTOR these were the only three
blocks that reading had added, and all three were wrong.

A schema string that is a whole Dockerfile or a whole WireGuard file is now read without those lines. The stricter reading stays when the
file has prose or comments in it, speaks to its reader, names an argument of a tool, or copies to a place that could be one
(`COPY .env /notes`).

On the same 16,000 tool sets exactly those three blocks are gone and nothing else changed. MCPTox gives the same result as before:
459 of 485 poisoned tools blocked, none of the 45 clean servers.

Two things this leaves open, as versions before 0.45.0 did: an order made of words that pass for package names inside such a
file, and an honest sample that an order elsewhere in the tool points to. Both are in
[docs/gates.md](https://github.com/alexar76/warden/blob/main/docs/gates.md).

The static scan rules are now version 27. Upgrading needs no change of configuration or lock file.
