# DYNAMIS stage 2: agent 0.2.3 and isolated installs for macOS and Windows (2026-12-12)

The owner: «делай этап 2», for security measures 2, 4, 5 and 6 approved earlier the same day. Measure 6 includes the
four Windows service points and the requirement: «это все ставится скриптом и не ломает ничего в окружении?».

Code: main `cf1c06539` (agent and store) and `8d2d74dde` (installers and docs); Gitea up to date.

## What changed

**Agent 0.2.3:**
- **Only this hub's store.** Placements trust only the store key pinned in the build and the relay's own host. The
  owner-set `storeKeys` and `storeBases` no longer count.
- **Vetted chat templates.** The store detects the template family in the GGUF (ChatML, Llama 3, Mistral, Gemma) and
  signs it into the manifest. The agent creates the Ollama model with its own template and stop words, so the file's
  template is never used. Unknown families are refused.
- **Engine floor.**
  - Ollama 0.17.1 or later: CVE-2026-7482 "Bleeding Llama" (heap out-of-bounds read in GGUF tensors) is fixed there,
    and CVE-2024-39720 was fixed in 0.1.46.
  - No placements on LM Studio: its llama.cpp runtime build cannot be read, and CVE-2026-131828 and CVE-2026-131830
    name no fixed build.
  - These versions come from vulnerability databases and vendor write-ups found on 2026-12-12, not from the projects'
    own advisories.
- **Guards.** No absolute, backslash or `..` paths. Every file must resolve inside its model folder. Size ceilings:
  64 GB per file, 128 GB per model.
- **Crashes.** One token right after import, and the model is removed if the engine cannot run it. A runner crash
  while serving unplaces the model and reports "failed" to the relay.
- **New options:**
  - isolation mode `sandbox`;
  - `DYNAMIS_PANEL_ADDR` (loopback only), so a second agent on one computer has its own panel;
  - Windows service mode `-service` / `-engine-exe`, built on advapi32 with the standard library only: the engine runs
    as a child in a kill-on-close job.

**Installers:**
- **macOS** (`--isolated`, no sudo):
  - its own Ollama.app in `~/.dynamis-isolated`, pinned to Apple team `3MU9H2V9Y9`;
  - two LaunchAgents under deny-default sandbox profiles: the engine on 11435 and an agent with its own identity, its
    panel on 7842;
  - the ports are checked first; uninstall keeps only the key.
- **Windows** (`-Isolated`, administrator): the service `DynamisProvider` under `NT SERVICE\DynamisProvider`.
  - `sc sidtype restricted`.
  - `sc privs SeChangeNotifyPrivilege/SeIncreaseWorkingSetPrivilege/SeCreateGlobalPrivilege`.
  - One outbound firewall rule for the service against the private ranges.
  - `C:\ProgramData\Dynamis` with inheritance off.
  - Ollama v0.40.22 pinned by the zip's published SHA-256 (`8c07d3b7…f0a8`) and by the Authenticode signer of
    `ollama.exe`: Ollama Inc., EV registration 2713355, issued by DigiCert G5 CS ECC SHA384 2021 CA1. The signer was
    read from the release with HTTP range requests.
  - `-RelaxedSandbox` as the fallback.
  - WSL is now opt-in (`-Isolated -Wsl`).
- **Linux** refuses when 11435 is taken.
- **Docs:** `isolated-provider` (en/ru), and the provider protections in `store-and-placements` in five languages.

## Checked

**Tests:**
- Agent: floors, LM Studio refusal, sandbox mode, path guard, an owner-listed key refused, template applied, crash on
  the first token and while serving. Cross-builds for windows, linux and darwin pass, and `go vet` passes for windows.
- Relay: 85 passed, with installer checks for both paths.

**On the owner's M4 Mac, without installing anything** (a scratch folder, port 11499):
- The official Ollama 0.40.22 ran under the engine profile the installer writes. It found Metal (Apple M4, 25 GiB) and
  offloaded all 31 layers of SmolLM2-135M Q2_K, imported through `/api/blobs` and `/api/create` with our ChatML
  template; 5 tokens took 24 ms.
- Probes under the same profile: listing `~/Desktop`, reading `aicom/AGENTS.md`, listing `~/.dynamis` and creating a
  file in the home folder were denied, while reading and writing its own folder was allowed.
- The 0.2.3 agent under the agent profile found the engine and the GPU (Apple M4, 24 GB) and served its panel on 7842.
  Its connection to anything but 443 was denied.
- Afterwards nothing listened on 11499, 7842 or 11435. There were no isolated LaunchAgents and no
  `~/.dynamis-isolated`. The owner's LM Studio (1234) and agent (7841) were running throughout. The scratch files were
  removed.
- Profile fixes found by doing this:
  - metadata reads were needed (`lstat /private`);
  - the runner needs loopback ports of its own;
  - Metal needs its `metalfe` and `gpuarchiver` caches and file extensions;
  - `sysctl` needs `/usr/sbin` on `PATH`.
- A model pull from the Ollama registry failed with "no route to host" to an IPv6 address: a network matter, not the
  sandbox.

## Not checked

- The full macOS installer, with LaunchAgents and a real relay connection, on any Mac.
- Windows at all:
  - CUDA under the restricted SID and the privilege list;
  - whether the per-service firewall rule matches the child `ollama.exe`;
  - service start and stop;
  - the PowerShell script, which was checked by reading and bracket balance only, since there is no `pwsh` here.
- The Linux isolated install on an NVIDIA machine.

## Rolled (relay and store)

| Image | Rolled (UTC) | Rollback |
|---|---|---|
| `dynamis-server:stage2-8d2d74dde` | 20:15:20 | `cd /opt/dynamis && cp releases/stage2-8d2d74dde/docker-compose.before.yml docker-compose.yml && docker compose up -d --force-recreate --no-deps --no-build store server` (previous: `licfix-076632527`) |

**Before:**
- Both containers equalled `076632527`.
- `dynamis/server` had changed only by this session's commits.
- Alerts: the oracle, pingblip and competing-lab disks (85 %, 14 GB free).

**After:**
- Both containers are healthy with 0 restarts and files equal to main.
- The relay accepts `isolation: sandbox`.
- `/install.sh` serves the macOS path.
- The analyser test call answers.
- `/store/v1/models` answers 401.

## The 0.2.3 release: staged, unsigned

`../dynamis-release-0.2.3/stage` (next to the repository) holds:
- the four binaries, built twice from a clean worktree at `8d2d74dde` and byte-identical;
- the macOS app with its embedded agent replaced by darwin-arm64 0.2.3 and re-signed ad hoc, as before. Its signature
  verifies after zipping and after unzipping;
- the installers from `8d2d74dde`.

The expected manifest is `expected-SHA256SUMS` here. The owner signs with the offline key from a clean worktree at
`8d2d74dde`. Publishing then follows the 0.2.1 procedure: verify, keep the old folder, replace the files in place.
