# Default MCP menus from release builds

The [public installation guide](https://modelmarket.dev/tools/mcp#stdio) lists the
exact default stdio names. Each [versioned JSON file](../../okx-a2mcp/src/mcp/menus/)
records the package version, executable, arguments, negotiated protocol and
SHA-256 of the entry point. The hash identifies the entry file only. Verify
the archive and its registry signature separately. Agent-internal operations,
initialization instructions and optional task tools do not belong in this list.

## Release check

Use Node 22 and the dependencies installed for both packages. From a clean checkout
run the following command with a fresh destination. It builds each project,
starts both stdio servers with a temporary home and blank configuration, reads
`initialize`, sends the initialized notification and requests `tools/list`.
No tool calls are made. A version mismatch, unexpected names or missing
reviewed reference stops the build. Ship the output directory including
`SHA256SUMS` alongside the release archives.

```sh
bash scripts/build_mcp_release_menus.sh .tmp-release-menus
```

For a clean installation, pass both package directories to check the registry
builds directly. Only use trusted packages. Start in an empty npm project
and use exact versions. Run the following example from the monorepo root.

```sh
set -eu
work=$(mktemp -d "$PWD/.tmp-menus.XXXXXXXX")
printf '%s\n' '{"name":"release-menu-test","private":true}' > "$work/package.json"
(cd "$work" && npm install --ignore-scripts --save-exact @alexar76/argus3@0.7.2 @aimarket/warden@0.46.0 && npm audit signatures)
bash scripts/build_mcp_release_menus.sh "$work/menus" \
  "$work/node_modules/@alexar76/argus3" "$work/node_modules/@aimarket/warden"
```

For a new version, use `node scripts/mcp-release-menu.mjs PACKAGE_ROOT --write NEW_FILE.json`
to create a separate candidate, inspect the changes and commit the reviewed file
under `deploy/mcp-menus/candidates/`. The collector refuses to overwrite a file.
After the actual release, compare the installed package with that file using
`--check`, then add the reviewed JSON to the gateway and register it in
[menus.js](../../okx-a2mcp/src/mcp/menus.js). Keep previous version URLs available.
Run the gateway tests before publication. Update the product links and compare
the live JSON with the verified local copy. WARDEN's deploy script checks the
manifest before linking it. The renderer leaves the source used by the package
build intact. The 0.46.1 candidate is excluded from the public menu.

ARGUS 0.7.2 and WARDEN 0.46.0 are already on npm. These files travel beside
the existing releases. Their published tarballs have not been modified.
