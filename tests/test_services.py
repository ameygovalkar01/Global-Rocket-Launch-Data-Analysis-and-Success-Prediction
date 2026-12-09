"""Unit tests for cache, rate limiter, circuit breaker, and API fallback pipeline."""
from __future__ import annotations

import asyncio

from backend.services.api_client import BREAKER, CACHE, RATE_LIMITER, call_external
from backend.services.cache import TTLCache
from backend.services.circuit_breaker import CircuitBreaker
from backend.services.rate_limit import RateLimiter


def test_ttl_cache_fresh_and_stale():
    cache = TTLCache()
    cache.set("k1", {"v": 1}, "2026-12-09T00:00:00Z", ttl_seconds=60)
    assert cache.get_fresh("k1") is not None
    assert cache.get_fresh("k1").value == {"v": 1}

    cache.set("k2", {"v": 2}, "2026-12-09T00:00:00Z", ttl_seconds=0)
    assert cache.get_fresh("k2") is None
    assert cache.get("k2") is not None


def test_rate_limiter_enforces_hourly_budget():
    rl = RateLimiter()
    rl.configure("ll2_test", max_calls=2, window_seconds=3600)
    assert rl.allow("ll2_test") is True
    assert rl.allow("ll2_test") is True
    assert rl.allow("ll2_test") is False
    assert rl.remaining("ll2_test") == 0


def test_circuit_breaker_trips_after_three_failures():
    cb = CircuitBreaker(failure_threshold=3, cooldown_seconds=600)
    assert cb.is_open("api_a") is False
    assert cb.record_failure("api_a") is False
    assert cb.record_failure("api_a") is False
    assert cb.record_failure("api_a") is True
    assert cb.is_open("api_a") is True
    cb.record_success("api_a")
    assert cb.is_open("api_a") is False


def test_api_client_breaker_and_fallback():
    CACHE.clear()
    BREAKER.reset("test_prov")
    RATE_LIMITER.configure("test_prov", max_calls=10, window_seconds=3600)
    RATE_LIMITER.reset("test_prov")

    calls = 0

    async def _failing_fetcher():
        nonlocal calls
        calls += 1
        raise RuntimeError("boom")

    async def _run():
        # Three consecutive failures should trip the circuit breaker
        for _ in range(3):
            res = await call_external(
                cache_key="launches_upcoming_test_fallback",
                sample_key="/launches/upcoming",
                source_id="ll2",
                source_name="Launch Library 2",
                limit_desc="15/h",
                ttl_seconds=60,
                guard_key="test_prov",
                fetcher=_failing_fetcher,
            )
            assert res["meta"]["source"] == "snapshot"
            assert len(res["data"]) > 0

        assert BREAKER.is_open("test_prov") is True
        # Fourth call must short-circuit via breaker without invoking fetcher again
        res4 = await call_external(
            cache_key="launches_upcoming_test_fallback",
            sample_key="/launches/upcoming",
            source_id="ll2",
            source_name="Launch Library 2",
            limit_desc="15/h",
            ttl_seconds=60,
            guard_key="test_prov",
            fetcher=_failing_fetcher,
        )
        assert res4["meta"]["source"] == "snapshot"
        assert calls == 3

    asyncio.run(_run())
    BREAKER.reset("test_prov")
