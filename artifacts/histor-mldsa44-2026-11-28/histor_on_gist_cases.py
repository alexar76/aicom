"""HISTOR's own note parser and verifiers over the six cases of the x402 #4457 gist (read as data)."""
import hashlib, json, sys
sys.path.insert(0, sys.argv[1])
from histor.checkpoint import (LOG_KEY_TYPE, NoteError, VerifierKey, parse_checkpoint_text, parse_note,
                               verify_cosignature, verify_log_signature, Note)
raw = open(sys.argv[2], "rb").read()
print("vectors.json sha256", hashlib.sha256(raw).hexdigest())
d = json.loads(raw)
ok = True
for case in d["cases"]:
    keys = [VerifierKey.parse(v) for v in case["trusted_vkeys"]]
    want = {s["name"]: s["result"] for s in case["expect"].get("signatures", [])}
    got = {}
    try:
        note = parse_note(case["note"])
        parse_checkpoint_text(note.text)
        for s in note.signatures:
            key = next((k for k in keys if k.name == s.name and k.key_id == s.key_id), None)
            if key is None:
                got[s.name] = "ignored"
            elif key.type_byte == LOG_KEY_TYPE:
                got[s.name] = "verified" if verify_log_signature(Note(note.text, (s,)), key) else "invalid"
            else:
                got[s.name] = "verified" if verify_cosignature(note.text, s, key) is not None else "invalid"
    except NoteError as exc:
        got = {"(note)": f"refused: {exc}"}
    same = all(got.get(n, "").split(" ")[0] == r.split(" ")[0] for n, r in want.items()) if want else True
    ok &= same
    print(f"{case['id']:<24} expect note {case['expect']['note']:<7} {'same' if same else 'DIFFERENT'}  "
          + " | ".join(f"{n.rsplit('/',1)[-1]}: {r}" for n, r in got.items()))
print("all six as the file says" if ok else "DIFFERENCES")
