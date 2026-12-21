# PyPI: aimarket-hub 3.26.0, aimarket-oracle-core 0.6.5, aimarket-gaia-gateway 0.6.1, aimarket-atlas 0.5.4 (prepared 2026-12-21)

Owner: «пупи готовь». Source: main `1c30c0810` (Gitea). Notes: `aimarket-hub/docs/release-3.26.0.md` (carries 3.23.3 to
3.26.0; PyPI had 3.23.2), `oracles/core/CHANGELOG.md` 0.6.5, `gaia/CHANGELOG.md` 0.6.1, `atlas/CHANGELOG.md` 0.5.4.

Built in a clean detached worktree of `1c30c0810` (no local changes) with `./scripts/publish_pypi.sh <pkg> --dry-run`:
freshness gate, `twine check` and the secret gate passed for all four. Every file in each wheel was compared with
`git show 1c30c0810:<path>`:

| wheel | files vs main |
|---|---|
| aimarket_hub-3.26.0 | 244: 238 identical at their path, 6 `static/ui/*` identical to `aimarket-hub/*.html,*.json` (copied by the build) |
| aimarket_oracle_core-0.6.5 | 12 of 12 identical |
| aimarket_gaia_gateway-0.6.1 | 111: 108 identical, 3 `gaia/_config/*.yaml` = `gaia/config/*.yaml` (force-include) |
| aimarket_atlas-0.5.4 | 90 of 90 identical |

The files are in `dist/` next to this README in the main checkout (gitignored, so they are not in git);
`SHA256SUMS` lists them.

## Upload order

Upload **aimarket-oracle-core 0.6.5 first**: aimarket-gaia-gateway 0.6.1 requires `aimarket-oracle-core>=0.6.5`.

From this folder, not with `publish_pypi.sh` (that script rebuilds from the shared checkout, which may hold other
sessions' uncommitted work):

```bash
cd artifacts/pypi-release-2026-12-21/dist
python3 -m twine upload aimarket_oracle_core-0.6.5*
python3 -m twine upload aimarket_hub-3.26.0* aimarket_gaia_gateway-0.6.1* aimarket_atlas-0.5.4*
```

After upload: compare PyPI's `digests.sha256` (`https://pypi.org/pypi/<pkg>/<version>/json`) with `SHA256SUMS`. A
rebuild by someone else may differ in archive metadata only; on a mismatch compare the files before deciding anything.
Then regenerate `gaia/uv.lock` (`uv lock` in `gaia/`), which still pins oracle-core 0.6.3 and cannot resolve 0.6.5
until it is on PyPI.
