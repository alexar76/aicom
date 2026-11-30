"""Inside the running container: the checkpoint the service serves carries the log's ML-DSA-44 line and it verifies
under the key the issuer document names. Prints one line; exit 0 only then."""
import json, sys, urllib.request
from histor.checkpoint import VerifierKey, parse_checkpoint_text, parse_note, verify_cosignature, verify_log_signature

def get(path):
    with urllib.request.urlopen("http://127.0.0.1:9490" + path, timeout=20) as r:
        return r.read().decode()

issuer = json.loads(get("/api/v1/issuer"))["checkpoint"]
pq = issuer.get("mldsa44")
if not pq:
    print("no mldsa44 entry in the issuer document"); sys.exit(2)
note = parse_note(get("/checkpoint"))
size = parse_checkpoint_text(note.text).tree_size
key, log_key = VerifierKey.parse(pq["vkey"]), VerifierKey.parse(issuer["vkey"])
if size < pq["fromTreeSize"]:
    print(f"waiting: newest head {size} is older than the key (first size {pq['fromTreeSize']})"); sys.exit(3)
own = [s for s in note.signatures if s.name == key.name and s.key_id == key.key_id]
ok = len(own) == 1 and verify_cosignature(note.text, own[0], key) is not None and verify_log_signature(note, log_key)
print(f"size {size}: {len(note.signatures)} lines, ML-DSA-44 key id {key.key_id.hex()}, first size {pq['fromTreeSize']}, "
      f"{'both of the log lines verify' if ok else 'DOES NOT VERIFY'}")
sys.exit(0 if ok else 1)
