"""Circuit breaker: after 3 consecutive failures, trip open for 10 minutes."""
from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class BreakerState:
    failures: int = 0
    open_until_mono: float = 0.0


class CircuitBreaker:
    """Per-API circuit breaker with configurable failure threshold and cooldown."""

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: int = 600) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._states: dict[str, BreakerState] = {}

    def is_open(self, key: str) -> bool:
        st = self._states.get(key)
        if not st:
            return False
        if st.open_until_mono > time.monotonic():
            return True
        if st.open_until_mono > 0.0:
            # Cooldown expired: transition to closed/half-open retry
            st.failures = 0
            st.open_until_mono = 0.0
        return False

    def record_success(self, key: str) -> None:
        self._states[key] = BreakerState(failures=0, open_until_mono=0.0)

    def record_failure(self, key: str) -> bool:
        """Increment failure count; return True if circuit just opened."""
        st = self._states.setdefault(key, BreakerState())
        st.failures += 1
        if st.failures >= self.failure_threshold:
            st.open_until_mono = time.monotonic() + self.cooldown_seconds
            return True
        return False

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._states.clear()
        else:
            self._states.pop(key, None)
