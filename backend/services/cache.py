"""In-memory TTL cache for external API responses."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


@dataclass
class CacheEntry:
    value: Any
    fetched_at_iso: str
    stored_at_mono: float
    ttl_seconds: int

    @property
    def age_seconds(self) -> int:
        return max(0, int(time.monotonic() - self.stored_at_mono))

    @property
    def is_fresh(self) -> bool:
        return self.age_seconds < self.ttl_seconds


class TTLCache:
    """Simple in-memory key-value cache with per-entry TTL."""

    def __init__(self) -> None:
        self._entries: dict[str, CacheEntry] = {}

    def get(self, key: str) -> CacheEntry | None:
        return self._entries.get(key)

    def get_fresh(self, key: str) -> CacheEntry | None:
        entry = self._entries.get(key)
        if entry is not None and entry.is_fresh:
            return entry
        return None

    def set(self, key: str, value: Any, fetched_at_iso: str, ttl_seconds: int) -> CacheEntry:
        entry = CacheEntry(
            value=value,
            fetched_at_iso=fetched_at_iso,
            stored_at_mono=time.monotonic(),
            ttl_seconds=ttl_seconds,
        )
        self._entries[key] = entry
        return entry

    def clear(self) -> None:
        self._entries.clear()
