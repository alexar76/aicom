# HISTOR 0.14.36: a server the previous log knew keeps its page

```bash
pip install aimarket-histor==0.14.36
```

The version on PyPI before this one is 0.14.33. 0.14.34 and 0.14.35 were not published; their changes are included.

- A server that left the registry before the log switch of 20 December 2026 is in no table of the current log, and its
  page and record answered 404 from that day: 3,478 of the 78,546 servers the previous log had pinned, 1,009 of them
  with recorded changes. `/s/{id}` and `GET /api/v1/servers/{id}` now answer from the previous log: the whole record,
  with `log` on the record and on every row, `server.thisLog` null and `predecessor.included` true. `?at=` and
  `?event=` work the same way. An id neither log knows is 404 as before; 503 with `Retry-After` when the previous log
  cannot be read just now.
- The page of such a server says whose record it is, in five languages, and links only to the log that holds it.
- A proof link follows the log that issued the label.
- From 0.14.35: every package run records which SDK and schema libraries the install resolved, and a change names the
  ones that moved (`libraries` in the change API); `examples/mcp-same-version-ci/` for authors of MCP servers; a package
  whose record is complete can be installed again at an unchanged version (off by default).
- From 0.14.34: changes from the log before 20 December carry their delivery links again.

0.14.36 changes no table. 0.14.35 added one column (migration 029).

Full list: [CHANGELOG.md](https://github.com/alexar76/histor/blob/main/CHANGELOG.md).
