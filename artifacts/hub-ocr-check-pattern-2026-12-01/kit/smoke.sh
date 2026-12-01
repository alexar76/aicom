#!/usr/bin/env bash
# smoke.sh NEW_TAG — no network: both files compile, and the check names its label and format.
set -euo pipefail
docker run --rm --network none --entrypoint python "$1" -c '
import json
for p in ("/app/aimarket_hub/halowerk_ocr.py", "/app/aimarket_hub/external_services.py"):
    compile(open(p).read(), p, "exec")
from aimarket_hub import halowerk_ocr as h
got = json.dumps(h._check_code("Sample code: AOB7", "Sample code", "LDLD"), separators=(",", ":"))
assert got == "{\"status\":\"format_mismatch\",\"label\":\"Sample code\",\"format\":\"LDLD\",\"positions\":[2]}", got
assert h._check_code("Sample code: A0B7", "Sample code", "LDLD")["status"] == "match"
print("smoke ok", got)
' 2>&1 | tail -1
