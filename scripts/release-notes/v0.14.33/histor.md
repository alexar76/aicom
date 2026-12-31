# HISTOR 0.14.33 — the PyPI build's ruff check passes

```bash
pip install aimarket-histor==0.14.33
```

The version on PyPI before this one is 0.14.19. Tag v0.14.32 exists on GitHub and stays; its
Publish PyPI run failed ruff check (I001 import order and B905 `zip()` without `strict=` in
`examples/mcp-upgrade-ci/`). This patch is that check passing, plus everything already in 0.14.32.

Full list: [CHANGELOG.md](https://github.com/alexar76/histor/blob/main/CHANGELOG.md).
