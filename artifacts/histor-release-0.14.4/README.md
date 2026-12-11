# aimarket-histor 0.14.4 release handoff

The package was prepared from commit `b5bdf7216` in local `main` on 10 December 2026.
The [changelog](../../histor/CHANGELOG.md) covers the head witness, the public robots statistics
and the cross-check additions included in the release tree.

The [published PyPI release](https://pypi.org/project/aimarket-histor/0.14.4/) contains both tested
files. They were downloaded after publication. Their SHA-256 values match the [prepared
checksums](SHA256SUMS) and the copies used by the publisher.

| File | SHA-256 |
|---|---|
| `aimarket_histor-0.14.4-py3-none-any.whl` | `e649c8d503fdb5b2b15390fd7900263332464582eae5b59db77d749537b3b481` |
| `aimarket_histor-0.14.4.tar.gz` | `d3cefe7668bd0424b0ccfc46aa882fc4428f8d339c651bee76760f8defe39ac8` |

The complete local suite reported 1,877 passed and 388 skipped. Both artifacts passed
`twine check --strict` and the distribution secret scan. The published wheel was installed
from PyPI in a fresh Python 3.12 environment. The installed metadata and module both report 0.14.4, the head guard
and witness app import, and the installed `histor issuer` entry point ran against isolated storage.
The locked dependency versions match 0.14.3.

PyPI recorded the wheel upload at 08:12:46 UTC and the source archive upload at 08:12:49 UTC on
10 December 2026. The live hosted signer and its separate witness already run the protection from
the [production rollout](../histor-host-move-2026-12-08/head-guard-rollout.md).
