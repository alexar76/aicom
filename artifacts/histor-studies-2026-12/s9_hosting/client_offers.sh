#!/usr/bin/env bash
# Which key-exchange groups a client runtime offers by default, seen from a local OpenSSL 3.6 test server that
# accepts X25519MLKEM768, X25519 and P-256 (in that order of preference). Each client connects with its runtime's
# default TLS settings (certificate checks off: the server's certificate is a throwaway self-signed one).
# Needs Docker and OpenSSL >= 3.5 on the host (Homebrew openssl@3). Prints one line per runtime.
#
#   ./client_offers.sh
set -u
O=${OPENSSL:-/opt/homebrew/opt/openssl@3/bin/openssl}
W=$(mktemp -d); cd "$W"
$O req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout k.pem -out c.pem -days 1 -subj /CN=localhost 2>/dev/null
PYC='import ssl,socket;c=ssl.create_default_context();c.check_hostname=False;c.verify_mode=ssl.CERT_NONE;s=c.wrap_socket(socket.create_connection(("host.docker.internal",18443)));s.send(b"GET / HTTP/1.0\r\n\r\n");s.recv(100);print(ssl.OPENSSL_VERSION)'
NJ='const t=require("tls");const s=t.connect(18443,"host.docker.internal",{rejectUnauthorized:false},()=>{s.write("GET / HTTP/1.0\r\n\r\n")});s.on("data",()=>{});s.on("close",()=>{console.log("OpenSSL "+process.versions.openssl);process.exit(0)})'
run() {
  name=$1; shift
  $O s_server -accept 18443 -cert c.pem -key k.pem -groups X25519MLKEM768:X25519:P-256 -tls1_3 -www -trace > srv.log 2>&1 &
  srv=$!; sleep 1
  lib=$(docker run --rm "$@" 2>&1 | tail -1)
  kill $srv 2>/dev/null; wait $srv 2>/dev/null
  offers=$(awk '/ClientHello/{f=1} /ServerHello/{f=0} f&&/NamedGroup/{print $2}' srv.log | sort -u | tr '\n' ' ')
  chosen=$(awk '/ServerHello/{f=1} f&&/NamedGroup/{print $2; exit}' srv.log)
  printf '%-22s key shares offered: %-36s chosen: %-16s %s\n' "$name" "$offers" "$chosen" "$lib"
}
for v in 3.11 3.12 3.13 3.14; do run "python:$v" "python:$v-slim" python -c "$PYC"; done
run "python:3.12 bookworm" "python:3.12-slim-bookworm" python -c "$PYC"
for v in 20 22.19 22.20 22 24; do run "node:$v" "node:$v-slim" node -e "$NJ"; done
rm -rf "$W"
