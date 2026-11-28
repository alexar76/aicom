"""Verify every signature line of a saved HISTOR checkpoint with HISTOR's own code: the log's two keys from the
saved issuer document, the witnesses' keys from the repository's list. Args: histor dir, checkpoint, issuer.json,
witnesses.json, sth.json."""
import json, sys, time, datetime
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from histor.checkpoint import (LOG_KEY_TYPE, Note, VerifierKey, parse_checkpoint_text, parse_note, verify_cosignature,
                               verify_log_signature)
from histor.cosign_cli import load_witnesses

text = Path(sys.argv[2]).read_text(encoding="utf-8")
issuer = json.loads(Path(sys.argv[3]).read_text())["checkpoint"]
sth = json.loads(Path(sys.argv[5]).read_text())
keys = [VerifierKey.parse(issuer["vkey"]), VerifierKey.parse(issuer["mldsa44"]["vkey"])]
keys += [k for t in load_witnesses(Path(sys.argv[4])) for k in t.vkeys]
note = parse_note(text)
cp = parse_checkpoint_text(note.text)
print(f"{cp.origin} size {cp.tree_size}, {len(note.signatures)} signature lines, {len(text.encode())} bytes; "
      f"the log's ML-DSA-44 key signs from size {issuer['mldsa44']['fromTreeSize']}; head time {sth['timestamp']}")
names = {0x01: "Ed25519 log signature", 0x04: "Ed25519 cosignature", 0x06: "ML-DSA-44 cosignature"}
bad = 0
for s in note.signatures:
    key = next((k for k in keys if k.name == s.name and k.key_id == s.key_id), None)
    if key is None:
        print(f"  {s.name:<50} {s.key_id.hex()} unknown key, ignored"); continue
    if key.type_byte == LOG_KEY_TYPE:
        ok, when = verify_log_signature(Note(note.text, (s,)), key), None
    else:
        when = verify_cosignature(note.text, s, key); ok = when is not None
    bad += not ok
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when)) if when else ""
    print(f"  {s.name:<50} {s.key_id.hex()} 0x{key.type_byte:02x} {names[key.type_byte]:<22} {'verified' if ok else 'INVALID'} {stamp}")
head = int(datetime.datetime.fromisoformat(sth["timestamp"].replace("Z", "+00:00")).timestamp())
own = next(s for s in note.signatures if s.key_id == keys[1].key_id)
print("the log's ML-DSA-44 line carries the head's own time:", verify_cosignature(note.text, own, keys[1]) == head)
sys.exit(1 if bad else 0)
