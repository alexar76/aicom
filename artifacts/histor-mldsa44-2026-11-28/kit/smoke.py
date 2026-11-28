"""Inside the candidate image, no network: the ML-DSA-44 vectors verify and their four refusals are refused, the
witness list with the second key of one witness loads, and a fresh SQLite store keeps two lines of one witness."""
import json, os, tempfile, time
from pathlib import Path

os.environ["HISTOR_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("HISTOR_DATABASE_URL", None)
import histor
# The application runs from /app; the image also holds an installed copy of the package it was built from.
assert histor.__file__ == "/app/histor/__init__.py", histor.__file__
from histor.checkpoint import (MLDSA44_TYPE, VerifierKey, mldsa44_available, parse_note, parse_signature_line,
                               verify_cosignature, verify_log_signature)
from histor.config import load_settings
from histor.cosign_cli import load_witnesses
from histor.service import build

assert mldsa44_available()
c = json.loads(Path("/kit/vectors.json").read_text())["checkpoints"]
pq = c["mldsa44"]
key = VerifierKey.parse(pq["vkey"])
assert key.type_byte == MLDSA44_TYPE and len(key.public_key) == 1312
note = parse_note(pq["cosignedNote"])
assert verify_log_signature(note, VerifierKey.parse(c["logVkey"]))
assert verify_cosignature(note.text, note.signatures[1], VerifierKey.parse(c["witness"]["vkey"])) is not None
t0 = time.perf_counter()
assert verify_cosignature(note.text, note.signatures[2], key) == pq["timestamp"]
ms = (time.perf_counter() - t0) * 1000
for bad in pq["negative"]:
    assert verify_cosignature(bad["text"], parse_signature_line(bad["line"].rstrip("\n")), VerifierKey.parse(bad["vkey"])) is None
targets = load_witnesses(Path("/kit/witnesses.json"))
two = [t for t in targets if len(t.vkeys) == 2]
assert len(targets) == 7 and len(two) == 1 and [k.type_byte for k in two[0].vkeys] == [4, 6], [len(t.vkeys) for t in targets]
services = build(load_settings())
try:
    store = services.store
    lines = [(s.name, s.render()) for s in note.signatures[1:]]
    same_name = [("w.example/w", ln.replace(name, "w.example/w", 1)) for name, ln in lines]
    assert store.store_cosignatures(8, same_name) == 2
    assert len(store.cosignature_lines(8)) == 1 and store.cosignature_lines(8)[0].count("\n") == 2
    assert store.store_cosignatures(8, same_name[:1]) == 1 and store.cosignature_lines(8)[0].count("\n") == 2
    assert store.latest_cosigned() == (8, 1)
finally:
    services.close()
print(f"smoke ok: ML-DSA-44 vectors (verify {ms:.0f} ms), witness list with two keys for one witness, two lines kept")
