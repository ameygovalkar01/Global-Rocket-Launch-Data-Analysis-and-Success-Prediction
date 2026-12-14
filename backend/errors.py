"""Central API error type, request-id context, and the {data, meta} error envelope."""
from __future__ import annotations

from contextvars import ContextVar
from typing import Any


class APIError(Exception):
    """Raised only when every fallback tier has failed (or for deliberate client errors)."""

    def __init__(self, status_code: int, message: str, *, source: str = "error", note: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.source = source
        self.note = note


REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="")


def error_envelope(message: str, *, source: str, note: str, request_id: str, fetched_at: str) -> dict[str, Any]:
    """The one error shape every /api/* failure must return."""
    return {
        "data": None,
        "meta": {
            "source": source,
            "note": note or message,
            "fetched_at": fetched_at,
            "age_seconds": 0,
            "request_id": request_id,
        },
    }
