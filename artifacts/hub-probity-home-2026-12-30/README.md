# Probity on the AIMarket home page · 30 December 2026

At 07:05 UTC the apex Hub began serving the block from main commit `5a39b23bc` in English, Russian, Spanish, French and Chinese. It links the two merged PRs and the passing receipt job in Probity's merge queue. [Public section](https://modelmarket.dev/?lang=en&v=5a39b23bc#probity-receipts)

| Path in the container | Previous SHA-256 | New SHA-256 |
| --- | --- | --- |
| `/app/terminal-home.html` | `fcc12c2867ce7ad2023fcb772b6c3dc005bd3730da0582e96ec053ff9f22efb2` | `ef0f21b8aef76811cac359da2f0880e1d14657a8c82dfa82b540ba2b06160a8a` |
| `/app/hub-ui-i18n.json` | `563c64aa76899ddfa396eada1a4b221ec48829edf952fb9b1fa045d96ad0e340` | `2d49b113649ccdc69d350b8800fa068d83ac6ffa09839ac0a742f543c3e687b3` |

Both live files matched the preceding main revision. Installed the dictionary first and atomically replaced each file. The running `modelmarket-hub` container kept its ID. Its health endpoint reported `ok` on 3.28.1. The files are in the running container's writable layer. When recreating the apex container, include both files from main in its image or apply them again from main.

Previous copies are on factory-vps under `/root/hub-probity-home-5a39b23bc/before/`. Rollback consists of copying those two files to temporary paths in `/app` and atomically moving them back to their original names. Verify the two previous hashes and check Hub health after the change.

The branding, landing and terminal tests passed (44). The application test client served the block only on the apex configuration. In Chromium, switching languages rendered the expected copy and all three links at 320, 390 and 1440 pixels. Public HTTPS returned the expected proof links and the full dictionary matched main byte for byte.
