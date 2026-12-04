# PyPI: aimarket-histor 0.13.1 and aimarket-hub 3.22.6 (prepared 2026-12-01)

Source: main 87b21c3a7 (Gitea). Notes: histor/CHANGELOG.md "0.13.1", aimarket-hub/docs/release-3.22.6.md.

Trial build from a clean worktree of 87b21c3a7 with `./scripts/publish_pypi.sh <pkg> --dry-run` (Python 3.12.13,
hatchling 1.33.0): freshness gate, twine check and secret gate passed for both.

| wheel | sha256 | files vs main 87b21c3a7 |
|---|---|---|
| aimarket_histor-0.13.1-py3-none-any.whl | 4c6475dfbfd645e48bb0d9df8ce1564b8e326fb2030cb4dc0a780c27d39c232c | 78 of 78 identical |
| aimarket_hub-3.22.6-py3-none-any.whl | 598c7fc4867abdb92a2db0e2da97eadd2665df603a04684d295f70b820c61e37 | 240 of 240 identical (234 under aimarket_hub/, 6 static/ui copied from aimarket-hub/*.html,*.json) |

Smoke from the wheels: `histor --version` and `histor declare --help` run; `aimarket_hub.__version__` = 3.22.6 and
`a2a.sign_agent_card` importable.

Tests at release prep: histor 1,784 passed, 357 skipped (PostgreSQL ones); hub 4,449 passed, 68 skipped, 3 failed —
the known three (test_mandates_hardening TestJobTree, test_pipeline_provider free graph,
test_terminal_search_evidence), which fail on 3.22.5's commit too.

After upload: compare PyPI's `digests.sha256` (`https://pypi.org/pypi/<pkg>/<ver>/json`) with the table; a rebuild by
the owner may differ only in archive metadata, so on a mismatch compare the files (as above) before deciding anything.

## Published (owner, 2026-12-01, PyPI times)

| file | uploaded | sha256 |
|---|---|---|
| aimarket_histor-0.13.1-py3-none-any.whl | 09:26:09Z | 4c6475dfbfd645e48bb0d9df8ce1564b8e326fb2030cb4dc0a780c27d39c232c (= trial build) |
| aimarket_histor-0.13.1.tar.gz | 09:26:11Z | 4e447134b8827af27b97a74abc3a6f2201d0dd3a972eb31434dded068201faeb |
| aimarket_hub-3.22.6-py3-none-any.whl | 09:28:57Z | 973bd2110a6845af38f922fec24c7739dcfede2edd45b4b7688a769f07936ace (differs from the trial in build metadata; all 240 files identical to main 87b21c3a7) |
| aimarket_hub-3.22.6.tar.gz | 09:28:59Z | 82d345431fb86dc4ea06adcf85f066783c70dc88f7118860cd9fffc33e78234b |

Installed from PyPI: `uvx --from aimarket-histor==0.13.1 histor declare --help` runs; aimarket-hub 3.22.6 imports
(Python 3.12), `a2a.sign_agent_card` present.
