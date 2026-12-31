# WARDEN 0.45.2

The npm package keeps the Open WebUI gateway, Python adapters and setup guide. The demo servers,
Docker Compose example and test scripts now live only in the repository. This removes nine files
from the package, including the test server that listens on all interfaces inside the Docker network.

Existing Open WebUI deployments need no configuration changes. The scanner rules, gateway behavior
and runtime dependencies are unchanged.

If you ran the checks from an unpacked npm package, run them from the WARDEN repository instead.
Both checks use the same published archive for the CLI, gateway and adapters where applicable.
After the release, use these commands with Docker running.

```sh
scripts/openwebui-live-check.sh --warden-version 0.45.2
scripts/openwebui-turnkey-check.sh --warden-version 0.45.2
```

The first check starts a preconfigured stack. The second runs setup, verifies the connections and
undoes the installation on a fresh instance. Both test masking of a synthetic key on read and
refusal of a separate attempt to send it.
