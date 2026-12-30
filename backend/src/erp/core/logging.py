"""Structured logs. Only named fields are written, so request bodies and secrets never appear."""

import json
import logging
import sys
from contextvars import ContextVar
from typing import Any

log_context: ContextVar[dict[str, Any] | None] = ContextVar("log_context", default=None)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "organization_id": None,
            **(log_context.get() or {}),
        }
        if record.exc_info and record.exc_info[0]:
            # The type and location only: messages can quote user input.
            entry["error"] = record.exc_info[0].__name__
            tb = record.exc_info[2]
            frames = []
            while tb:
                frames.append(f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}")
                tb = tb.tb_next
            entry["trace"] = frames[-8:]
        return json.dumps(entry, default=str)


def configure(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # Access logs would contain query strings, including Google sign-in codes.
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)
