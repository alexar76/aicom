# HISTOR 0.14.34 on log v2: delivery links on the previous log's changes

Live since 30 December 2026, 05:49 UTC, on `histor-new` (`histor-log-v2-log-1`).

- Image `histor-log-v2:delivery-01434-20261229` (`sha256:2731910a…`), built from `main-07bed752c` (`sha256:27a79b07…`)
  with three files of main `3c59e4f6d`: `app.py`, `delivery_links.py`, `__init__.py`. All other Python files already
  equalled main.
- Switched after the daily crawl (finished 01:36 UTC). Tree 849,551 before, 849,556 after.
- Checked on the loopback and the public address: server `15a674f0502e8fdc` shows vet402 links on changes 1006690,
  374562, 366203, 292055 and 266802; before, on 1006690 only. The page shows the link inside `#change-266802`.
- MOMUS rebound to the new image.
- Not changed: `/api/v1/changes/{id}` for ids below 1,000,000 is answered by the previous log, without links.
- Rollback: `bash /root/histor-delivery-01434-20261229/roll.sh rollback` on the host.
- PyPI still has 0.14.33.
