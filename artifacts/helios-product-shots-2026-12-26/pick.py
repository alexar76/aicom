"""Pick the kept screens out of the candidates and name them <repo>-shot-NN.jpg.

    python3 pick.py CANDIDATES_ROOT final/      # CANDIDATES_ROOT holds cand/, cand2/, cand3/ (three capture runs)

Left out on purpose: half-loaded or blank pages, wallet and top-up panels, and screens in another language."""
import hashlib
import sys
from pathlib import Path

from PIL import Image

KEEP = {
    "alien-monitor": ["cand2/alien-monitor--0-00", "cand2/alien-monitor--1-01", "cand2/alien-monitor--0-03", "cand2/alien-monitor--0-01", "cand2/alien-monitor--1-00"],
    "aicom": ["cand2/aicom--0-01", "cand2/aicom--0-04", "cand2/aicom--0-06", "cand2/aicom--0-00", "cand2/aicom--0-08"],
    "metis": ["cand3/metis--0-00", "cand3/metis--3-01", "cand3/metis--0-01", "cand3/metis--3-00"],
    "aimarket-hub": ["cand/aimarket-hub--0-00", "cand/aimarket-hub--0-02", "cand/aimarket-hub--0-03", "cand/aimarket-hub--0-04", "cand/aimarket-hub--1-00"],
    "aimarket-mcp": ["cand2/aimarket-mcp--0-00", "cand2/aimarket-mcp--2-01", "cand2/aimarket-mcp--2-00", "cand2/aimarket-mcp--2-02", "cand2/aimarket-mcp--2-03"],
    "aimarket-protocol": ["cand2/aimarket-mcp--2-04", "cand2/aimarket-protocol--0-00", "cand2/aimarket-protocol--0-01", "cand2/aimarket-protocol--0-02", "cand2/aimarket-protocol--0-03"],
    "oracles": ["cand2/oracles--0-00", "cand2/oracles--0-03", "cand2/oracles--0-06", "cand2/oracles--0-04", "cand3/oracles--0-07"],
    "platon": ["cand3/platon--0-00", "cand2/oracles--0-01", "cand3/platon--0-04", "cand3/platon--0-02"],
    "dioscuri": ["cand/dioscuri--0-00", "cand/dioscuri--0-02", "cand/dioscuri--0-01", "cand/dioscuri--0-03"],
    "theoros": ["cand/theoros--0-00", "cand/theoros--0-01", "cand/theoros--0-02", "cand/theoros--0-03", "cand/theoros--0-04"],
    "helios": ["cand/helios--0-00", "cand/helios--0-03", "cand/helios--0-07", "cand/helios--0-01"],
    "aimarket-courses": ["cand/aimarket-courses--0-00", "cand/aimarket-courses--0-01", "cand/aimarket-courses--0-03", "cand/aimarket-courses--0-04"],
    "warden": ["cand/warden--0-00", "cand/warden--0-01", "cand/warden--0-05", "cand/warden--0-06", "cand/warden--0-02"],
    "histor": ["cand/histor--0-00", "cand/histor--1-00", "cand/histor--0-01", "cand/histor--0-02", "cand/histor--1-01"],
    "skopos": ["cand/skopos--0-00", "cand/skopos--0-01", "cand/skopos--0-02", "cand/skopos--0-03"],
}
root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
seen, lines = {}, []
for repo, names in KEEP.items():
    for i, name in enumerate(names, 1):
        dest = out / f"{repo}-shot-{i:02d}.jpg"
        im = Image.open(root / f"{name}.png").convert("RGB")
        assert im.size == (1080, 1920), (name, im.size)
        im.save(dest, quality=90)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        assert digest not in seen, (dest.name, seen.get(digest))
        seen[digest] = dest.name
        lines.append(f"{digest}  {dest.name}")
(out.parent / "final.sha256").write_text("\n".join(lines) + "\n")
print(len(lines), "screens of", len(KEEP), "products,", sum(p.stat().st_size for p in out.glob("*.jpg")) // 1024, "KB")
