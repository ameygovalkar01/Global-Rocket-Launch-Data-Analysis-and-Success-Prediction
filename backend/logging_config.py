"""Structured logging configuration for the Launch Analytics backend using structlog.

- JSON output in production (when LOG_FORMAT=json or LOG_FORMAT=production)
- Readable console output in dev (when LOG_FORMAT=console/pretty, or unset)
- Configurable via LOG_FORMAT env var.
- Redacts secrets (NASA api_key, tokens, etc.) from log events and URLs.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any, Dict

import structlog
from structlog.processors import JSONRenderer, TimeStamper

# ---------------------------------------------------------------------------
# Environment config
# ---------------------------------------------------------------------------

LOG_FORMAT = os.getenv("LOG_FORMAT", "console").strip().lower()
# Supported values:
#   "json" / "production" -> JSON log lines
#   "console" / "pretty" / anything else -> readable key=value console output

# Sensitive keys that must never appear verbatim in logs
SENSITIVE_KEYS = {"api_key", "token", "password", "secret", "credential"}


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(s in lowered for s in SENSITIVE_KEYS)


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return "***REDACTED***"
    return value


def _redact_sensitive_data(
    _logger: Any, _method_name: str, event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Redact sensitive fields from log events (api_key, token, etc.)."""
    for key in list(event_dict.keys()):
        if _is_sensitive_key(key):
            event_dict[key] = _redact_value(event_dict[key])
    return event_dict


def _strip_url_query_params(
    _logger: Any, _method_name: str, event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Strip sensitive query parameters from URL fields so secrets never appear in logs."""
    if "url" not in event_dict:
        return event_dict

    from urllib.parse import parse_qs, urlparse, urlunparse

    parsed = urlparse(str(event_dict["url"]))
    params = parse_qs(parsed.query, keep_blank_values=True)
    filtered = {k: v for k, v in params.items() if not _is_sensitive_key(k)}
    cleaned_query = "&".join(
        f"{k}={v[0]}" if len(v) == 1 else f"{k}=" for k, v in filtered.items()
    )
    if filtered:
        parsed = parsed._replace(query=cleaned_query)
    else:
        parsed = parsed._replace(query="")
    event_dict["url"] = urlunparse(parsed)
    return event_dict


def configure_logging() -> None:
    """Set up structlog with JSON output in production, console output in dev."""
    processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        TimeStamper(fmt="iso", utc=True),
        _redact_sensitive_data,
        _strip_url_query_params,
    ]

    if LOG_FORMAT in ("json", "production"):
        processors.append(JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a configured structlog logger for the given module name."""
    return structlog.get_logger(name)