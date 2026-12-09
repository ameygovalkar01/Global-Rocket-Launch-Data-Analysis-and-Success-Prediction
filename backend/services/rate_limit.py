"""Per-API sliding-window calls/hour rate guard."""
from __future__ import annotations

import time
from collections import deque


class RateLimiter:
    """Tracks timestamps per provider key and enforces max calls per window."""

    def __init__(self) -> None:
        self._windows: dict[str, deque[float]] = {}
        self._limits: dict[str, tuple[int, int]] = {}

    def configure(self, key: str, max_calls: int, window_seconds: int = 3600) -> None:
        self._limits[key] = (max_calls, window_seconds)
        self._windows.setdefault(key, deque())

    def allow(self, key: str, max_calls: int | None = None, window_seconds: int = 3600) -> bool:
        if key not in self._limits:
            self.configure(key, max_calls or 60, window_seconds)
        limit, win = self._limits[key]
        now = time.monotonic()
        q = self._windows[key]
        cutoff = now - win
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def remaining(self, key: str) -> int:
        if key not in self._limits:
            return 0
        limit, win = self._limits[key]
        now = time.monotonic()
        q = self._windows[key]
        cutoff = now - win
        while q and q[0] < cutoff:
            q.popleft()
        return max(0, limit - len(q))

    def reset(self, key: str | None = None) -> None:
        if key is None:
            for q in self._windows.values():
                q.clear()
        elif key in self._windows:
            self._windows[key].clear()
