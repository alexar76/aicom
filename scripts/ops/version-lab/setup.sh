#!/usr/bin/env bash
# Turn a fresh Ubuntu 24.04 virtual machine into a set of package sandboxes for one study run.
# Run as root inside the VM:   sudo bash version-lab-setup.sh
#
# What it does, in order: checks the machine; installs Docker (Ubuntu's package) and gVisor (Google's signed
# repository, key and release pinned); closes the home network to everything in this VM; puts the working folders in
# memory; runs HISTOR's own sandbox installer with the service on 127.0.0.1 only; proves the isolation; measures.
# It asks for nothing, sends nothing anywhere, and can be run again. SLOTS=n overrides the number of sandboxes.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE=/var/lib/histor-sandbox
GVISOR_RELEASE=20261005
GVISOR_KEY=6F1DF85E3A71C24918E727D56FC6D554E32BD943  # gitleaks:allow — public gVisor apt GPG fingerprint, not a secret
say() { printf '\n== %s\n' "$*"; }
die() { printf '\nSTOP: %s\n' "$*" >&2; exit 1; }

say "1/7 Machine"
[ "$(id -u)" -eq 0 ] || die "run it with sudo"
. /etc/os-release
[ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = 24.04 ] || die "this needs Ubuntu 24.04, here is ${PRETTY_NAME:-unknown}"
[ -d /run/systemd/system ] || die "systemd is not running"
ARCH="$(dpkg --print-architecture)"
CPUS="$(nproc)"
MEM_GB="$(awk '/MemTotal/{printf "%d", $2/1048576}' /proc/meminfo)"
DISK_GB="$(df -BG --output=avail / | tail -1 | tr -dc 0-9)"
VIRT="$(systemd-detect-virt || true)"
echo "Ubuntu $VERSION_ID $ARCH, $CPUS threads, $MEM_GB GB memory, $DISK_GB GB free, virtualization: $VIRT"
[ "$VIRT" != none ] || [ "${ALLOW_BARE:-0}" = 1 ] || die "this is not a virtual machine; strangers' code should not run on a real one"
[ "$MEM_GB" -ge 7 ] || die "give the machine at least 8 GB of memory"
[ "$DISK_GB" -ge 20 ] || die "at least 20 GB of free disk is needed for the images"
if [ -d /mnt/hgfs ] && [ -n "$(ls -A /mnt/hgfs 2>/dev/null)" ]; then
  die "a VMware shared folder is mounted in /mnt/hgfs: switch Shared Folders off in the machine's settings"
fi
# One sandbox: 1 CPU, up to 1 GB while installing, and its files in memory, a study keeps two copies of an installation.
# Two threads and 6 GB stay for the system.
FIT_CPU=$((CPUS - 2)); FIT_MEM=$(((MEM_GB - 6) / 4))
AUTO=$((FIT_CPU < FIT_MEM ? FIT_CPU : FIT_MEM)); [ "$AUTO" -ge 1 ] || AUTO=1
# A home line is the narrow place, not the processor: with 22 at once 277 of 900 installs broke, most on HISTOR's 360 s
# limit, and the speed test gave 211 an hour; with 4 at once, on another machine and line, 306 an hour and none broken.
[ "$AUTO" -le 4 ] || AUTO=4
SLOTS="${SLOTS:-$AUTO}"
[[ "$SLOTS" =~ ^[1-9][0-9]?$ ]] || die "SLOTS must be a number from 1 to 99"
echo "sandboxes at once: $SLOTS"

say "2/7 Docker and gVisor"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq docker.io docker-buildx ca-certificates curl gnupg openssl iptables nftables python3 xz-utils sudo git > /dev/null
mkdir -p /etc/docker; [ -s /etc/docker/daemon.json ] || echo '{}' > /etc/docker/daemon.json
systemctl enable --now docker > /dev/null 2>&1
if ! command -v runsc > /dev/null; then
  T="$(mktemp -d)"
  curl -fsSL --retry 3 https://gvisor.dev/archive.key -o "$T/key"
  GOT="$(gpg --homedir "$T" --show-keys --with-colons "$T/key" 2>/dev/null | awk -F: '$1=="fpr"{print $10; exit}')"
  [ "$GOT" = "$GVISOR_KEY" ] || die "gVisor's signing key is not the expected one (got ${GOT:-nothing})"
  gpg --homedir "$T" --dearmor < "$T/key" > /usr/share/keyrings/gvisor-archive-keyring.gpg
  rm -rf "$T"
  echo "deb [arch=$ARCH signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases $GVISOR_RELEASE main" \
    > /etc/apt/sources.list.d/gvisor.list
  apt-get update -qq
  apt-get install -y -qq runsc > /dev/null
fi
docker info --format '{{json .Runtimes}}' | grep -q '"runsc"' || { runsc install > /dev/null; systemctl reload docker; sleep 2; }
runsc --version | head -1

say "3/7 The home network is closed to this machine"
# Everything here may open connections to the internet, nothing may open one to a private address: not the
# router's page, not a printer, not another computer. The two exceptions are what the VM needs from VMware itself:
# addresses (DHCP) and names (DNS to the resolver the VM was given). Replies to a login from Windows still pass.
GW="$(ip -4 route show default | awk '{print $3; exit}')"
DNS="$( { resolvectl dns 2>/dev/null || true; grep -h ^nameserver /etc/resolv.conf || true; } | grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}' | grep -v '^127\.' | sort -u | paste -sd, - )"
DNS_RULE=""
[ -z "$DNS" ] || DNS_RULE="ip daddr { $DNS } meta l4proto { tcp, udp } th dport 53 accept"
cat > /etc/version-lab.nft <<NFT
table inet versionlab
delete table inet versionlab
table inet versionlab {
  set private4 { type ipv4_addr; flags interval; elements = { 10.0.0.0/8, 100.64.0.0/10, 169.254.0.0/16, 172.16.0.0/12, 192.168.0.0/16 } }
  chain from_vm {
    type filter hook output priority -10; policy accept;
    ct state established,related accept
    oifname { "lo", "docker0" } accept
    oifname "br-*" accept
    udp dport { 67, 68 } accept
    $DNS_RULE
    ip daddr @private4 counter reject with icmp type admin-prohibited
    ip6 daddr fc00::/7 counter reject
  }
  chain from_containers {
    type filter hook forward priority -10; policy accept;
    ct state established,related accept
    ${DNS_RULE:+iifname "docker0" $DNS_RULE}
    iifname { "docker0", "br-*" } ip daddr @private4 counter reject with icmp type admin-prohibited
    iifname { "docker0", "br-*" } meta nfproto ipv6 counter drop
    iifname { "docker0", "br-*" } udp dport 53 accept
    iifname { "docker0", "br-*" } tcp dport { 53, 80, 443 } accept
    iifname { "docker0", "br-*" } counter reject with icmp type admin-prohibited
  }
}
NFT
nft -c -f /etc/version-lab.nft
cat > /etc/systemd/system/version-lab-firewall.service <<'UNIT'
[Unit]
Description=Version lab: no connections from this VM to private addresses
Before=network-pre.target docker.service
Wants=network-pre.target
DefaultDependencies=no
After=local-fs.target
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/version-lab.nft
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable version-lab-firewall > /dev/null 2>&1
systemctl restart version-lab-firewall
echo "closed: private addresses; open: the internet on 80 and 443 for package installs; names from: ${DNS:-the internet}"

say "4/7 Working folders in memory"
id histor-sandbox > /dev/null 2>&1 || useradd --system --home-dir "$STATE" --create-home --shell /bin/sh histor-sandbox
U="$(id -u histor-sandbox)"; G="$(id -g histor-sandbox)"
install -d -o "$U" -g "$G" -m 0750 "$STATE" "$STATE/runs"; install -d -o "$U" -g "$G" -m 0755 "$STATE/trace"
RUNS_GB=$((SLOTS * 3))
sed -i '/ version-lab$/d;/#version-lab/d' /etc/fstab
{ echo "tmpfs $STATE/runs tmpfs size=${RUNS_GB}g,uid=$U,gid=$G,mode=0750,nosuid,nodev 0 0 #version-lab"
  echo "tmpfs $STATE/trace tmpfs size=2g,uid=$U,gid=$G,mode=0755,nosuid,nodev 0 0 #version-lab"; } >> /etc/fstab
systemctl daemon-reload
for d in runs trace; do if mountpoint -q "$STATE/$d"; then mount -o remount "$STATE/$d"; else mount "$STATE/$d"; fi; done
df -h --output=target,size "$STATE/runs" "$STATE/trace" | tail -2

say "5/7 Sandboxes (HISTOR's installer; it builds five images, this is the longest step)"
if [ ! -s /etc/histor-sandbox.env ]; then
  (umask 077; printf 'HISTOR_SANDBOX_TOKEN=%s\nHISTOR_SANDBOX_CERT=%s\nHISTOR_SANDBOX_KEY=%s\n' \
    "$(openssl rand -hex 32)" "$STATE/tls/cert.pem" "$STATE/tls/key.pem" > /etc/histor-sandbox.env)
fi
sed -i '/^HISTOR_SANDBOX_LISTEN=/d;/^HISTOR_SANDBOX_SLOTS=/d' /etc/histor-sandbox.env
printf 'HISTOR_SANDBOX_LISTEN=127.0.0.1:9443\nHISTOR_SANDBOX_SLOTS=%s\n' "$SLOTS" >> /etc/histor-sandbox.env
chown root:histor-sandbox /etc/histor-sandbox.env; chmod 0640 /etc/histor-sandbox.env
# One image download that breaks off fails the whole installer; finished layers are kept, so another try is short.
: > /var/log/version-lab-install.log
for try in 1 2 3; do
  if HISTOR_SANDBOX_IP=127.0.0.1 bash "$HERE/sandbox/install.sh" >> /var/log/version-lab-install.log 2>&1; then break; fi
  grep -a "^FAILED" /var/log/version-lab-install.log | sort -u || true
  [ "$try" -lt 3 ] || die "the sandbox installer failed three times; the whole log is /var/log/version-lab-install.log"
  echo "try $try did not finish, once more"; sleep 15
done
grep -a -E "^built" /var/log/version-lab-install.log | sed 's/ (sha256.*//' || true
install -o root -g root -m 0755 "$HERE/lab.py" /usr/local/bin/version-lab
install -d -m 0755 /var/lib/version-lab
# The studies: the same service, started through a wrapper that adds them (studies/observer.py).
install -o root -g root -m 0755 "$HERE/observer.py" /usr/local/bin/version-lab-observe
install -d /etc/systemd/system/histor-sandbox.service.d
printf '[Service]\nExecStart=\nExecStart=/usr/local/bin/version-lab-observe serve\n' > /etc/systemd/system/histor-sandbox.service.d/version-lab.conf
systemctl daemon-reload; systemctl restart histor-sandbox
for _ in $(seq 30); do ss -Hltn | grep -q '127.0.0.1:9443' && break; sleep 1; done

say "6/7 Isolation"
GATEWAY="$GW" version-lab check || die "the isolation check failed: nothing may be run on this machine until it passes"

echo "the studies, on a package made to do what they look for:"
version-lab selftest || die "the studies do not see what they should: nothing may be run on this machine until they do"

say "7/7 Speed: eight known packages, three times each"
version-lab bench
printf '\nDONE. Send back everything from "1/7" down.\n'
