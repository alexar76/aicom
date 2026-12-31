# HISTOR 0.14.32 — a signed daily baseline, one history across the log switch, MCP statistics

```bash
pip install aimarket-histor==0.14.32
```

The version on PyPI before this one is 0.14.19. This release covers 0.14.20 to 0.14.32.

**A signed daily baseline (0.14.24, 0.14.27, 0.14.28, 0.14.31).** `/datasets/baseline/histor-baseline.jsonl.gz` holds
the current tool-set digest of every server HISTOR reads. Rows also say which annotations the server showed and which
other observers read the same set. Packages that start only with the old MCP SDK are in it, and in `/check`.

**One history across the log switch (0.14.21 to 0.14.25, 0.14.30).** The log moved to its second instance on
20 December. A server's record, its page, `/check`, the cross-check and the weekly numbers now read both logs, and
each row names the log it came from.

**Statistics (0.14.23, 0.14.26, 0.14.32).** `/mcp-statistics` and `/api/v1/mcp-statistics`: how many servers the
official registry lists, how many answer, how often their tool definitions change. From 0.14.32 the registry's figures
hold only the registry's entries; HISTOR's own collection of other servers is a separate group.

**For clients.** `histor mcp` states what each of its tools does (annotations, 0.14.20). `/api/v1/check` no longer
turns away a program that checks a list of servers (0.14.29).

**Fixed in 0.14.32.** A finished week is counted again once it is over. `/security-feed.xml?watch=…` holds the watched
servers' newest events even when others were busier. A server that never changed says 0, not an empty cell.

Full list: [CHANGELOG.md](https://github.com/alexar76/histor/blob/main/CHANGELOG.md).
