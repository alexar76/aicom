# DYNAMIS agent 0.2.1 release (2026-12-12)

The owner's words: «Да, выпускай», then «Да, подпиши».

The release is served at `https://dynamis.modelmarket.dev/download/` since 16:47:19 UTC. `SHA256SUMS` and
`SHA256SUMS.sig` here are the published manifest and its signature.

## Contents

The release is built from main `7d8fe69c2` with go1.27.1, by `dynamis/clients/agent/build.sh` flags.

| File | Notes |
|---|---|
| `dynamis-agent-{darwin-arm64,darwin-amd64,linux-amd64,windows-amd64.exe}` | Agent 0.2.1: placements need `-isolation`; see `artifacts/dynamis-isolation-and-tape-2026-12-12/` |
| `dynamis-provider-macos.zip` | The Flutter panel app of 2026-12-10 with its embedded agent replaced: it was 0.1.0 and is now the darwin-arm64 0.2.1 build. The app is re-signed ad hoc, as before; `codesign --verify --deep --strict` passes before zipping and after `ditto -x` |
| `install.sh`, `install.ps1` | From main. The previous manifest listed the 08:13 installers, while the relay already served main's `install.sh`; `install.ps1` had only a text change (probation and payout wallet, `f2f38c007`) |

## How it was built and signed

- This session built the four binaries twice from a clean tree: byte-identical. The expected manifest was written
  from that build.
- The parent session ran `build.sh` with the owner's offline release key from a clean temporary worktree at
  `7d8fe69c2`. Its `SHA256SUMS` equals the expected one, and the signature verifies with `release-public.pem`. The
  key path is not recorded.
- A first signing run from the main checkout gave different hashes for the four binaries. Go stamps
  `vcs.revision` and `vcs.modified=true`, and that checkout held other sessions' uncommitted files. That output was
  discarded. **Build releases from a clean worktree.**

## Published

competing-lab, `/opt/dynamis/downloads`, under `flock downloads-release.lock`:
- The previous folder is copied to `/opt/dynamis/downloads.before-0.2.1-20261212` (the 0.1.5 release of 08:13,
  manifest `15bfd38b…`).
- Each file was replaced in place by an atomic rename inside the folder, with `SHA256SUMS` and the `.sig` last.

**Trap.** The relay container bind-mounts `/opt/dynamis/downloads` at `/app/downloads`, and `/download/*` is served
by the relay. A bind mount follows the folder, not its name. A first attempt swapped the folder by renaming it, and
the relay kept serving the old files from the renamed folder. The folder was put back at once and updated in place;
nothing was served half-way. **Never replace the folder; replace its files.**

## Checked

- **Public download into an empty folder:**
  - `openssl dgst -verify release-public.pem` gives `Verified OK`;
  - `shasum -c SHA256SUMS` passes all 7 files, the installers fetched from `/install.sh` and `/install.ps1`
    included;
  - `dynamis-agent-darwin-arm64 -version` gives 0.2.1, and so does the agent inside the macOS app, whose signature
    verifies.
- **Existing agents.** The agent has no self-update: a new version arrives only when a provider reruns the
  installer, so nothing is forced on running or paused providers. The owner's Mac provider `p63a…`, agent 0.1.5,
  stays connected and paused, and its binary is unchanged.

## Rollback

```sh
cd /opt/dynamis && flock downloads-release.lock sh -ec 'for f in dynamis-agent-darwin-arm64 dynamis-agent-darwin-amd64 \
  dynamis-agent-linux-amd64 dynamis-agent-windows-amd64.exe dynamis-provider-macos.zip install.ps1 install.sh \
  SHA256SUMS SHA256SUMS.sig; do cp -p downloads.before-0.2.1-20261212/$f downloads/.$f.tmp && \
  mv -f downloads/.$f.tmp downloads/$f; done'
```

`/install.sh` comes from the relay image, not this folder. A rollback of the folder leaves it at main's version.
