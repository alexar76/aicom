"""The support chat answers on the operator's provider key: one hourly ceiling for all callers (audit 2026-12-02)."""

import pytest
from fastapi import HTTPException

from web.backend.api import support_chat


def test_the_hourly_ceiling_is_shared_by_every_address(monkeypatch):
    monkeypatch.setenv("AIFACTORY_SUPPORT_MAX_PER_HOUR", "3")
    monkeypatch.setattr(support_chat, "_HOUR_HITS", [])
    for _ in range(3):
        support_chat._budget_check()
    with pytest.raises(HTTPException) as refused:
        support_chat._budget_check()
    assert refused.value.status_code == 429
    # An hour later the ceiling is free again.
    monkeypatch.setattr(support_chat, "_HOUR_HITS", [t - 3601 for t in support_chat._HOUR_HITS])
    support_chat._budget_check()
