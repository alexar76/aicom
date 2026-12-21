# PyPI: aimarket-hub 3.26.1, aimarket-oracle-core 0.6.5, aimarket-gaia-gateway 0.6.1, aimarket-atlas 0.5.4, aimarket-symmartys 0.6.3 (prepared 2026-12-21)

Owner: «пупи готовь», then «Примеры запросов у наших сервисов. - готовь». Notes:
`aimarket-hub/docs/release-3.26.0.md` (carries 3.23.3 to 3.26.1; PyPI had 3.23.2), `oracles/core/CHANGELOG.md` 0.6.5,
`gaia/CHANGELOG.md` 0.6.1, `atlas/CHANGELOG.md` 0.5.4, `symmartys/CHANGELOG.md` 0.6.3.

Built in clean detached worktrees with `./scripts/publish_pypi.sh <pkg> --dry-run`: freshness gate, `twine check` and the
secret gate passed for all five. Every file in each wheel was compared with `git show <commit>:<path>`:

| wheel | built from | files vs main |
|---|---|---|
| aimarket_hub-3.26.1 | `66c80e7a1` | 244: 238 identical at their path, 6 `static/ui/*` identical to `aimarket-hub/*.html,*.json` (copied by the build) |
| aimarket_symmartys-0.6.3 | `66c80e7a1` | 25 of 25 identical |
| aimarket_oracle_core-0.6.5 | `1c30c0810` | 12 of 12 identical (unchanged since) |
| aimarket_gaia_gateway-0.6.1 | `1c30c0810` | 111: 108 identical, 3 `gaia/_config/*.yaml` = `gaia/config/*.yaml` (force-include) |
| aimarket_atlas-0.5.4 | `1c30c0810` | 90 of 90 identical |

hub 3.26.0 was prepared first and replaced by 3.26.1 the same day (never uploaded). The files are in `dist/` next to this
README in the main checkout (gitignored, not in git); `SHA256SUMS` lists them.

The SYMMARTYS sdist holds a binary the secret gate checks with `cryptography`; the gate takes the monorepo's `.venv`
Python for that. In a clean worktree without `.venv` it fell back to the build venv, which has no `cryptography`, and
stopped with "inspection failed (RuntimeError)". With the monorepo's `.venv` linked in, both archives pass.

## Upload order

Upload **aimarket-oracle-core 0.6.5 first**: aimarket-gaia-gateway 0.6.1 and aimarket-symmartys 0.6.3 require
`aimarket-oracle-core>=0.6.5`.

From this folder, not with `publish_pypi.sh` (that script rebuilds from the shared checkout, which may hold other
sessions' uncommitted work):

```bash
cd artifacts/pypi-release-2026-12-21/dist
python3 -m twine upload aimarket_oracle_core-0.6.5*
python3 -m twine upload aimarket_hub-3.26.1* aimarket_gaia_gateway-0.6.1* aimarket_atlas-0.5.4* aimarket_symmartys-0.6.3*
```

After upload: compare PyPI's `digests.sha256` (`https://pypi.org/pypi/<pkg>/<version>/json`) with `SHA256SUMS`. A
rebuild by someone else may differ in archive metadata only; on a mismatch compare the files before deciding anything.
Then regenerate `gaia/uv.lock` and `symmartys/uv.lock` (`uv lock` in each), which cannot resolve oracle-core 0.6.5 until
it is on PyPI. HISTOR 0.14.19 is its own task (§233 in the colleague task list; its build from main now includes the
sample requests).
