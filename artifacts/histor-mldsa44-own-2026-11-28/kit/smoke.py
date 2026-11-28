"""Inside the candidate image, no network, a fresh SQLite store in a temporary directory: with the setting on the
log makes its ML-DSA-44 key, signs a head made after it and not one made before, and a second start keeps the key."""
import os, tempfile
os.environ["HISTOR_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("HISTOR_DATABASE_URL", None)
os.environ["HISTOR_PROFILE"] = "dev"
import histor
assert histor.__file__ == "/app/histor/__init__.py", histor.__file__
from histor import merkle
from histor.checkpoint import VerifierKey, parse_note, verify_cosignature, verify_log_signature, sign_checkpoint
from histor.config import load_settings
from histor.service import build

def grow(services, n, start):
    with services.store.db.transaction() as tx:
        tx.lock_log()
        for i in range(start, start + n):
            services.store.append_leaf(tx, merkle.leaf_hash(f"leaf-{i}".encode()))
    return services.logbook.publish_sth()

os.environ["HISTOR_CHECKPOINT_MLDSA44"] = "0"
services = build(load_settings())
assert services.checkpoint_cosigner is None
old_head = grow(services, 2, 0)
services.close()
os.environ["HISTOR_CHECKPOINT_MLDSA44"] = "1"
settings = load_settings()
services = build(settings)
c = services.checkpoint_cosigner
assert c is not None and c.from_size == 3 and c.line(old_head) == ""
head = grow(services, 1, 2)
line = c.line(head)
note = parse_note(sign_checkpoint(services.key, settings.checkpoint_origin, 3, bytes.fromhex(head["rootHash"])) + line)
key = VerifierKey.parse(c.vkey)
assert len(note.signatures) == 2 and verify_cosignature(note.text, note.signatures[1], key) is not None and c.line(head) == line
info = settings.checkpoint_mldsa44_key_path.stat()
assert info.st_size == 32 and info.st_mode & 0o777 == 0o600
vkey = c.vkey
services.close()
services = build(load_settings())
assert services.checkpoint_cosigner.vkey == vkey and services.checkpoint_cosigner.from_size == 3
services.close()
print("smoke ok: key made once, head after it signed and verified, head before it not signed, restart keeps the key")
