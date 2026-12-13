"""Suppressed exceptions can contain private payloads, even in chained errors."""

import logging
import urllib.error

from core.logging_utils import log_suppressed
from core.pipeline_worker_notify import notify_pipeline_worker_wake


def test_worker_wake_diagnostic_omits_transport_error_and_cause(monkeypatch, caplog):
    def offline(*args, **kwargs):
        try:
            raise ValueError("synthetic-inner-canary")
        except ValueError as cause:
            raise urllib.error.URLError("synthetic-outer-canary") from cause

    monkeypatch.setenv("AIFACTORY_PIPELINE_WORKER_WAKE", "1")
    monkeypatch.setenv("AIFACTORY_WORKER_HEALTH_HOST", "127.0.0.1")
    monkeypatch.setenv("AIFACTORY_WORKER_HEALTH_PORT", "8091")
    monkeypatch.setattr("urllib.request.urlopen", offline)
    with caplog.at_level(logging.DEBUG, logger="core.pipeline_worker_notify"):
        notify_pipeline_worker_wake()
    assert "canary" not in caplog.text
    assert "pipeline worker wake skipped" in caplog.text
    assert "URLError" in caplog.text
    assert caplog.records[-1].exc_info is None
    assert caplog.records[-1].funcName == "notify_pipeline_worker_wake"


def test_implicit_exception_is_safe_and_preserves_caller_formatting(caplog):
    logger = logging.getLogger(__name__)
    try:
        raise ValueError("synthetic-canary")
    except ValueError:
        log_suppressed(logger, "skipped item %d", 3, level=logging.WARNING)
        log_suppressed(logger, "no details", exc_info=False, level=logging.WARNING)
    assert "synthetic-canary" not in caplog.text
    assert "skipped item 3" in caplog.messages[-2]
    assert "ValueError" in caplog.messages[-2]
    assert caplog.messages[-1] == "no details"
    assert caplog.records[-2].levelno == logging.WARNING


def test_no_active_exception_keeps_plain_message(caplog):
    log_suppressed(logging.getLogger(__name__), "HTTP %d", 503, level=logging.WARNING)
    assert caplog.messages[-1] == "HTTP 503"
    assert caplog.records[-1].exc_info is None
