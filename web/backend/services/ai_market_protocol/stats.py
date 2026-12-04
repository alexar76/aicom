"""Live feed of external AI market invocations."""

from __future__ import annotations

import json
import time
from collections import deque
from typing import Any

from web.backend.services.ai_market_protocol.paths import stats_path


def append_stat(event: dict[str, Any]) -> None:
    row = {"time": time.time(), **event}
    p = stats_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_recent_stats(*, limit: int = 50) -> list[dict[str, Any]]:
    p = stats_path()
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as log:
        lines = deque(log, maxlen=max(1, min(limit, 200)))
    out: list[dict[str, Any]] = []
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            # Historical pipeline events also stored the signed bill's lookup ID.
            if row.get("type") == "pipeline":
                row.pop("trace_id", None)
            out.append(row)
    return out
