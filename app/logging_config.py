"""Structured logging configuration."""

from __future__ import annotations

import logging
import sys
import time
import uuid
from contextvars import ContextVar

trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")


class TraceFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = trace_id_var.get("-")
        return True


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s level=%(levelname)s trace_id=%(trace_id)s "
            "logger=%(name)s message=%(message)s"
        )
    )
    handler.addFilter(TraceFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


def new_trace_id() -> str:
    return uuid.uuid4().hex[:16]


class RequestTimer:
    def __init__(self) -> None:
        self.start = time.perf_counter()

    @property
    def latency_ms(self) -> float:
        return (time.perf_counter() - self.start) * 1000
