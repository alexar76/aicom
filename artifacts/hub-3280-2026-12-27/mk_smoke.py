"""mk_smoke.py — write smoke.py: smoke_body.py with AWS's genuine documents of October 2022 (the test fixture) inside, because the
smoke runs from stdin in an image without network and without the test files."""
import json
from pathlib import Path
here = Path(__file__).parent
real = json.loads((here / "../../aimarket-hub/tests/fixtures/nitro-documents.json").read_text())
docs = {k: real[k] for k in ("document", "debug_mode")}
(here / "smoke.py").write_text((here / "smoke_body.py").read_text().replace("REAL = {}", "REAL = " + json.dumps(docs)))
