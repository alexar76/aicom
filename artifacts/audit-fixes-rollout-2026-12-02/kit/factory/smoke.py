"""Run inside the new image from /app, no network: the support chat's shared hourly ceiling and the guard's
blocking issues for an admin file it cannot check.
    docker run --rm --network none -w /app --tmpfs /scratch:rw,mode=1777 -e AIFACTORY_DATA_ROOT=/scratch \
        -v smoke.py:/tmp/smoke.py:ro --entrypoint python3 IMAGE -c "exec(compile(open('/tmp/smoke.py').read(), '/tmp/smoke.py', 'exec'))"
"""
import os
import pathlib

from fastapi import HTTPException

os.environ["AIFACTORY_SUPPORT_MAX_PER_HOUR"] = "3"
from web.backend.api import support_chat  # noqa: E402

support_chat._HOUR_HITS[:] = []
for _ in range(3):
    support_chat._budget_check()
try:
    support_chat._budget_check()
    raise SystemExit("the fourth message of the hour was let through")
except HTTPException as exc:
    assert exc.status_code == 429
support_chat._HOUR_HITS[:] = [t - 3601 for t in support_chat._HOUR_HITS]
support_chat._budget_check()

import security.prod_startup_guard as guard  # noqa: E402

tmp = pathlib.Path(os.environ.get("AIFACTORY_DATA_ROOT", "/tmp"))
broken = tmp / "users.json"
broken.write_text("{not json", encoding="utf-8")
os.environ["AIFACTORY_PROD"] = "1"
os.environ["ADMIN_USERS_PATH"] = str(broken)
guard.legacy_admin_path = lambda: tmp / "absent.json"
issues = guard.production_startup_issues()
assert any("could not be read" in i for i in issues), "an unreadable admin file did not block the start"
print("factory smoke ok;", support_chat.__file__, "| guard issues with a broken admin file:", len(issues))
