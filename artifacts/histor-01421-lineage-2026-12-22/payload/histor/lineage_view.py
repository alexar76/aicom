"""A server's history across a log switch (histor-tlog/2 §3.4), as readers see it.

A successor log starts its own history, so its own ``first_pinned``, ``unchanged_since`` and ``changes`` begin at the
switch. On 2026-12-20 that made every server look first pinned on the switch day to readers that compare HISTOR's
summary over time (CrawlCheck's daily comparison, 2026-12-21). The predecessor log is frozen and its record of each
server was imported once from its signed final snapshot (``histor lineage import-predecessor-servers``, migration
028). The fields a reader already uses carry the whole history:

- ``firstPinned``: the earliest pin in either log.
- ``unchangedSince``: the predecessor's, when this log first read the same tool set the predecessor last held and has
  recorded no change since; otherwise this log's.
- ``changes``: the predecessor's changes plus this log's, plus one when this log, having recorded no change, holds
  another set than the predecessor's last (after changes here, the set this log first read is not in the row).

What this log alone recorded stays readable as ``thisLog``; the predecessor's record is under ``predecessor``. Labels,
proofs, change ids and the log's own tables are not touched: this is a reading of two logs, not an entry in either.
"""

from __future__ import annotations

from typing import Any


def merged(t: dict[str, Any], p: dict[str, Any] | None) -> dict[str, Any]:
    """*t* (a ``targets`` row of this log) with first_pinned, unchanged_since and changes read across the switch."""
    if not p or not p.get("first_pinned"):
        return t
    own_first, own_since, own_changes = t.get("first_pinned"), t.get("unchanged_since"), int(t.get("changes") or 0)
    first = min(x for x in (own_first, p["first_pinned"]) if x)
    since, changes = own_since, own_changes + int(p.get("changes") or 0)
    if own_first:
        # This log has read the server. With no change recorded here, the set it first pinned is its current one.
        if own_changes == 0 and t.get("current_toolset"):
            if t["current_toolset"] == p.get("toolset"):
                since = p.get("unchanged_since") or own_since
            elif p.get("toolset"):
                changes += 1  # the set moved between the predecessor's last reading and this log's first
    else:
        # Not read by this log yet: what HISTOR last knew is the predecessor's.
        since = p.get("unchanged_since")
    return {**t, "first_pinned": first, "unchanged_since": since, "changes": changes}


def this_log(t: dict[str, Any]) -> dict[str, Any]:
    """What this log alone recorded about the server."""
    return {"firstPinned": t.get("first_pinned"), "unchangedSince": t.get("unchanged_since"),
            "changes": t.get("changes")}


def predecessor_record(p: dict[str, Any] | None) -> dict[str, Any] | None:
    """The predecessor log's record of the server when it was frozen."""
    if not p:
        return None
    return {"firstPinned": p.get("first_pinned"), "unchangedSince": p.get("unchanged_since"),
            "toolSetDigest": p.get("toolset"), "toolCount": p.get("tool_count"), "changes": p.get("changes"),
            "lastObserved": p.get("last_observed")}
