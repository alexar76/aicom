"""Verify every signature line of HISTOR's newest cosigned checkpoint with HISTOR's own code and the repository's
witness list. Public data only: the checkpoint and the issuer document."""
import json, sys, time, urllib.request
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from histor.checkpoint import (LOG_KEY_TYPE, Note, VerifierKey, parse_checkpoint_text, parse_note, verify_cosignature,
                               verify_log_signature)
from histor.cosign_cli import load_witnesses

BASE = "https://histor.modelmarket.dev"
def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "histor-checkpoint-check/1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(), dict(r.headers)

text, headers = get(sys.argv[3] if len(sys.argv) > 3 else "/api/v1/log/checkpoint/cosigned")
log_key = VerifierKey.parse(json.loads(get("/api/v1/issuer")[0])["checkpoint"]["vkey"])
keys = [log_key] + [k for t in load_witnesses(Path(sys.argv[2])) for k in t.vkeys]
note = parse_note(text)
cp = parse_checkpoint_text(note.text)
print(f"{cp.origin} size {cp.tree_size}, {len(note.signatures)} signature lines, {len(text.encode())} bytes; "
      f"Histor-Witnesses: {headers.get('Histor-Witnesses') or headers.get('histor-witnesses')}")
names = {0x01: "Ed25519 log signature", 0x04: "Ed25519 cosignature", 0x06: "ML-DSA-44 cosignature"}
bad = 0
for s in note.signatures:
    key = next((k for k in keys if k.name == s.name and k.key_id == s.key_id), None)
    if key is None:
        print(f"  {s.name:<52} {s.key_id.hex()} unknown key, ignored"); continue
    if key.type_byte == LOG_KEY_TYPE:
        ok, when = verify_log_signature(Note(note.text, (s,)), key), None
    else:
        when = verify_cosignature(note.text, s, key); ok = when is not None
    bad += not ok
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when)) if when else ""
    print(f"  {s.name:<52} {s.key_id.hex()} 0x{key.type_byte:02x} {names[key.type_byte]:<22} "
          f"{'verified' if ok else 'INVALID'} {stamp} ({len(s.signature)} signature bytes)")
sys.exit(1 if bad else 0)
