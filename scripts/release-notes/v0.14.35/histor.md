# HISTOR 0.14.35: which libraries moved, and a check for authors

```bash
pip install aimarket-histor==0.14.35
```

The version on PyPI before this one is 0.14.33. 0.14.34 was not published; its change is included.

- Every package run records which SDK and schema libraries the install resolved, and a change between two runs names the
  ones that moved (`libraries` in the change API). In our study of 30 December 2026, 38 of 150 packages served another tool
  list at the same package version once their dependencies had moved.
- `examples/mcp-same-version-ci/`: a script for authors of MCP servers that compares what a published version lists today
  with what it listed on its release day.
- A package whose record is complete can be installed again at an unchanged version. Off by default
  (`HISTOR_PACKAGE_REPEAT_DAYS`, `HISTOR_PACKAGE_REPEAT_PER_CRAWL`).
- Changes from the log before 20 December carry their delivery links again.

The database gets one new column (migration 029); older changes keep an empty value there.

Full list: [CHANGELOG.md](https://github.com/alexar76/histor/blob/main/CHANGELOG.md).
