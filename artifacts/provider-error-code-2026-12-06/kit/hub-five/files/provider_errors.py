"""What a buyer may learn from a provider's error answer.

Since 2026-12-02 the hub does not forward a provider's error body: its text may describe a
private service (paths, hosts, stack traces). The buyer then saw only ``Provider returned 402``
and could not tell "this provider needs a spending allowance" from "its daily cap is spent".

A stable error code is not a diagnostic: it is part of the provider's public interface
(``{"error": "allowance_required", "detail": "..."}``, or ``{"error": {"code": ...}}``). Only
that code is passed on, and only when it looks like one: a short identifier of letters, digits
and underscores. Free text, numbers, dotted hosts and paths never match.
"""
from __future__ import annotations

import re
from typing import Any

_CODE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")


def provider_error_code(resp: Any) -> str | None:
    """The provider's stable error code from a JSON error body, or None."""
    try:
        body = resp.json()
    except (ValueError, RecursionError, AttributeError, TypeError):
        return None
    if not isinstance(body, dict):
        return None
    candidates = [body.get("error"), body.get("code")]
    if isinstance(body.get("error"), dict):
        candidates.insert(0, body["error"].get("code"))
    for value in candidates:
        if isinstance(value, str) and _CODE.fullmatch(value):
            return value
    return None


def provider_error_detail(resp: Any) -> str:
    """``Provider returned <status>``, with the provider's error code when it gave one."""
    code = provider_error_code(resp)
    detail = f"Provider returned {resp.status_code}"
    return f"{detail} ({code})" if code else detail
