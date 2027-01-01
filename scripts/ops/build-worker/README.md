# Build worker

Generated products are untrusted code, and so are the install hooks of their dependencies. The
factory's container holds provider keys and every product's data, so since `febbc9fe2` it refuses to
run such code itself. This service runs it: one throw-away gVisor container per command, on the
factory's host, outside the factory's container.

| File | What it is |
|---|---|
| `aicom_build_worker.py` | the host service (Python standard library only) |
| `sandbox_init.py` | the first process in a job's container |
| `Dockerfile` | the job image: the factory's Python, packages, Node and npm, nothing else |
| `install.sh` | runtimes, service, socket folder; safe to run again |
| `live_check.py` | real attempts to get out, run on the host against the service |
| `../../../core/isolated_worker.py` | the factory's side |

## What a job can and cannot do

- It sees `<data>/code/<product>` (or a scratch folder under `<data>/isolated_work`) and no other file of
  the factory. Installs, builds, migrations and seeds write to it. Tests, property checks and servers
  get a view whose changes stay in memory and disappear.
- It runs as uid 10001 in its own gVisor kernel without capabilities, on a read-only system.
- Its environment is what the factory passes after `scrub_child_env`. The image carries no settings.
- Its only way out is an HTTPS proxy in the service. Installs reach the npm and PyPI registries; everything
  else reaches the hosts in `hosts_run`. Names that resolve to private addresses are not dialled. The
  host, other jobs and the factory cannot be reached.
- Limits by class: `build` (writes; one at a time, 1.5 GB), `check` (two, 768 MB), `serve` (four, 512 MB).
  A job waits until the host has enough free memory and is stopped when the disk runs low.
- After a job that could write, links leading out of the product and special files are removed, because the
  factory reads the folder afterwards with its own rights.

A request names a command, a product directory and a few switches. It cannot name an image, a host
path, a volume or a capability, so the factory needs no access to Docker.

## Install or update

```bash
# 1. gVisor: runsc, containerd-shim-runsc-v1 and, since the releases of 2026, the folder gvisor-bin
#    (gvisor_sentry is enough) in /usr/local/bin. Do not install the package here: its installer
#    restarts Docker. Take the files from the release, or from a host that has them,
#    and compare the hashes.
# 2. The job image, from the factory image that is going to run:
docker build --pull=false --network none --build-arg FACTORY_IMAGE=<factory image> -t aicom-build-job:<date> .
docker tag aicom-build-job:<date> aicom-build-job:current
# 3. The service:
./install.sh
# 4. Real sandboxes, real attempts to get out (about a minute):
python3 live_check.py
```

The factory's container needs the folder `/var/lib/aicom-build-worker/sock` mounted (the folder, not the
socket: a restart makes a new socket) and `AIFACTORY_ISOLATED_WORKER_SOCKET=<mount>/worker.sock`. It no
longer needs `/var/run/docker.sock`.

Settings go to `/etc/aicom-build-worker.json`; the names and defaults are at the top of the service.
Rebuild the job image whenever the factory's image changes its Python packages or Node.

## When it does not answer

Gates wait a minute for a restart. If it stays away, the pipeline stops taking tasks and logs "Isolated worker does
not answer" every five minutes: no product loses a repair round to it. Nothing runs on the host instead.

```bash
systemctl status aicom-build-worker
journalctl -u aicom-build-worker -n 50
```

## Limits worth knowing

- gVisor and Docker are one boundary. A flaw in gVisor is a flaw here; update `runsc` with its releases.
- Chromium opens generated pages inside the factory's container during browser checks. That is a browser's
  sandbox, not this one.
- Products that call a host outside `hosts_run` get a refusal. It is named in the job's error output.
