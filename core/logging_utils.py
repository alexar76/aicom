"""Shared helpers for logging suppressed exceptions (audit: avoid silent ``pass``)."""

from __future__ import annotations

import logging
import sys
from typing import Any


def log_suppressed(
    logger: logging.Logger,
    message: str,
    *args: Any,
    exc_info: bool | BaseException = True,
    level: int = logging.DEBUG,
) -> None:
    """Keep the caller's safe message, location and exception type.

    Tracebacks, chained errors and exception text may contain credentials.
    Never attach them to a log record, even when a handler runs at DEBUG.
    """
    exc = sys.exception() if exc_info is True else exc_info
    if isinstance(exc, BaseException):
        name = type(exc).__name__
        message += f" [{name if name.isidentifier() else 'Exception'}]"
    logger.log(level, message, *args, stacklevel=2)
