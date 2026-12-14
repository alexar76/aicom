"""Install the exact wheel files in the /app source tree of a NEW image."""
import hashlib
import importlib.metadata
import zipfile
from pathlib import Path
import sys
import os

app = Path("/app")
package = app / "aimarket_hub"
wheel = next(Path(__file__).parent.glob("*.whl"))
with zipfile.ZipFile(wheel) as archive:
    entries = [n for n in archive.namelist() if n.startswith("aimarket_hub/")]
    assert len(entries) == 244
    for name in entries:
        target = app / name
        assert target.resolve() == target and target.is_relative_to(package) and ".." not in target.parts
        if not target.is_file() or target.read_bytes() != archive.read(name):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
        if name.startswith("aimarket_hub/static/ui/"):
            top = app / target.name
            assert top.is_file() and not top.is_symlink()
            top.write_bytes(archive.read(name))
    for name in entries:
        assert (app / name).read_bytes() == archive.read(name)
        assert Path(importlib.metadata.distribution("aimarket-hub").locate_file(name)).read_bytes() == archive.read(name)
sys.path.insert(0,str(app))
os.chdir(app)
import aimarket_hub
from aimarket_hub.api import create_app
assert aimarket_hub.__version__ == importlib.metadata.version("aimarket-hub") == "3.22.9"
assert Path(aimarket_hub.__file__).parent == package
print("Verified Hub", aimarket_hub.__version__,len(entries),hashlib.sha256(wheel.read_bytes()).hexdigest())
