"""Unit tests for cache, rate limiter, circuit breaker, and API fallback pipeline."""
from __future__ import annotations

import asyncio

from backend.services import api_client
from backend.services.api_client import (
    BREAKER,
    CACHE,
    RATE_LIMITER,
    call_external,
    fetch_iss_crew,
    fetch_iss_position,
    fetch_upcoming_launches,
)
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


def test_iss_crew_ll2_expeditions_fallback_with_mock_fixture(monkeypatch):
    CACHE.clear()
    BREAKER.reset()
    RATE_LIMITER.reset("iss_crew")
    RATE_LIMITER.reset("ll2")

    calls: list[tuple[str, dict | None]] = []
    ll2_expedition_fixture = {
        "count": 1,
        "results": [
            {
                "id": 168,
                "name": "Expedition 75",
                "spacestation": {"id": 4, "name": "International Space Station"},
                "crew": [
                    {"id": 1, "role": {"role": "Commander"}, "astronaut": {"name": "Pyotr Dubrov"}},
                    {"id": 2, "role": {"role": "Flight Engineer"}, "astronaut": {"name": "Anna Kikina"}},
                    {"id": 3, "role": {"role": "Flight Engineer"}, "astronaut": {"name": "Anil Menon"}},
                    {"id": 4, "role": {"role": "Flight Engineer"}, "astronaut": {"name": "Jessica Watkins"}},
                    {"id": 5, "role": {"role": "Flight Engineer"}, "astronaut": {"name": "Jessica Watkins"}},
                ],
            }
        ],
    }

    async def _mock_get_json(url, params=None, timeout=None, **_kwargs):
        calls.append((url, params))
        if "corquaid.github.io" in url:
            raise RuntimeError("primary crew feed unavailable")
        if url == "https://ll.thespacedevs.com/2.3.0/expeditions/":
            return ll2_expedition_fixture
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(api_client, "_get_json", _mock_get_json)
    monkeypatch.setattr(api_client, "write_disk_snapshot", lambda *_a, **_kw: None)

    res = asyncio.run(fetch_iss_crew())
    assert res["meta"]["source"] == "cache"
    assert res["data"] == {
        "count": 4,
        "names": ["Pyotr Dubrov", "Anna Kikina", "Anil Menon", "Jessica Watkins"],
    }
    assert calls[0][0].startswith("https://corquaid.github.io/")
    assert calls[1] == (
        "https://ll.thespacedevs.com/2.3.0/expeditions/",
        {"is_active": "true", "space_station": 4, "mode": "detailed"},
    )


def test_ll2_v230_launches_with_mock_fixture(monkeypatch):
    CACHE.clear()
    BREAKER.reset()
    RATE_LIMITER.reset("ll2")

    calls: list[tuple[str, dict | None]] = []
    ll2_launches_fixture = {
        "results": [
            {
                "name": "Falcon 9 | Starlink Group",
                "status": {"abbrev": "Go"},
                "net": "2026-12-12T10:00:00Z",
                "launch_service_provider": {"name": "SpaceX"},
                "rocket": {"configuration": {"name": "Falcon 9"}},
                "pad": {"name": "Cape Canaveral SLC-40", "location": {"country": {"alpha_3_code": "USA"}}},
                "mission": {"orbit": {"abbrev": "LEO"}},
            }
        ]
    }

    async def _mock_get_json(url, params=None, timeout=None, **_kwargs):
        calls.append((url, params))
        assert url == "https://ll.thespacedevs.com/2.3.0/launches/upcoming/"
        return ll2_launches_fixture

    monkeypatch.setattr(api_client, "_get_json", _mock_get_json)
    monkeypatch.setattr(api_client, "write_disk_snapshot", lambda *_a, **_kw: None)

    res = asyncio.run(fetch_upcoming_launches())
    assert res["meta"]["source"] == "cache"
    assert res["data"] == [
        {
            "name": "Falcon 9 | Starlink Group",
            "provider": "SpaceX",
            "rocket": "Falcon 9",
            "pad": "Cape Canaveral SLC-40",
            "country_code": "USA",
            "orbit": "LEO",
            "status": "Go",
            "net": "2026-12-12T10:00:00Z",
        }
    ]


def test_corquaid_filters_non_iss_and_deduplicates(monkeypatch):
    CACHE.clear()
    BREAKER.reset()
    RATE_LIMITER.reset("iss_crew")

    corquaid_fixture = {
        "people": [
            {"name": "Zhu Yangzhu", "iss": False},
            {"name": "Pyotr Dubrov", "iss": True},
            {"name": "Anil Menon ", "iss": True},
            {"name": "Anil Menon", "iss": True},
            None,
        ]
    }

    async def _mock_get_json(url, params=None, timeout=None, **_kwargs):
        assert url == "https://corquaid.github.io/international-space-station-APIs/JSON/people-in-space.json"
        return corquaid_fixture

    monkeypatch.setattr(api_client, "_get_json", _mock_get_json)
    monkeypatch.setattr(api_client, "write_disk_snapshot", lambda *_a, **_kw: None)

    res = asyncio.run(fetch_iss_crew())
    assert res["meta"]["source"] == "cache"
    assert res["data"] == {"count": 2, "names": ["Pyotr Dubrov", "Anil Menon"]}


def test_ll2_429_does_not_retry_and_respects_shared_budget(monkeypatch):
    import httpx

    CACHE.clear()
    BREAKER.reset()
    RATE_LIMITER.reset("ll2")

    attempts = 0
    req = httpx.Request("GET", "https://ll.thespacedevs.com/2.3.0/launches/upcoming/")
    resp_429 = httpx.Response(429, request=req)

    class _FakeClient:
        def __init__(self, **_kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def get(self, _url, params=None):
            nonlocal attempts
            attempts += 1
            return resp_429

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)

    res = asyncio.run(fetch_upcoming_launches())
    assert attempts == 1
    assert res["meta"]["source"] == "snapshot"


def test_iss_position_fast_failover_and_cache_source(monkeypatch):
    CACHE.clear()
    BREAKER.reset()
    RATE_LIMITER.reset("iss")

    calls: list[tuple[str, float | None, int | None]] = []

    async def _mock_get_json(url, params=None, timeout=None, retry_guard_key=None, max_retries=2):
        calls.append((url, timeout.read if timeout else None, max_retries))
        if "wheretheiss.at" in url:
            raise RuntimeError("timed out")
        if "open-notify.org" in url:
            return {"iss_position": {"latitude": "12.34", "longitude": "56.78"}}
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(api_client, "_get_json", _mock_get_json)
    monkeypatch.setattr(api_client, "write_disk_snapshot", lambda *_a, **_kw: None)

    live_res = asyncio.run(fetch_iss_position())
    assert live_res["meta"]["source"] == "live"
    assert live_res["data"]["latitude"] == 12.34
    assert calls == [
        ("https://api.wheretheiss.at/v1/satellites/25544", 4.5, 0),
        ("http://api.open-notify.org/iss-now.json", 3.5, 2),
    ]

    cached_res = asyncio.run(fetch_iss_position())
    assert cached_res["meta"]["source"] == "cache"
    assert len(calls) == 2


def test_health_status_idle_and_degraded_on_fallback():
    api_client._SOURCE_STATUS.clear()
    api_client._register_default_sources()
    by_name = {s["name"]: s for s in api_client.source_statuses()}
    assert by_name["SpaceX API"]["status"] == "ok"
    assert by_name["Launch Library 2"]["status"] == "idle"
    assert by_name["NASA DONKI"]["status"] == "idle"

    CACHE.clear()
    BREAKER.reset("test_deg")
    RATE_LIMITER.configure("test_deg", max_calls=5, window_seconds=3600)
    RATE_LIMITER.reset("test_deg")

    async def _fail():
        raise RuntimeError("upstream down")

    res = asyncio.run(
        call_external(
            cache_key="nasa_flares",
            sample_key="/nasa/flares",
            source_id="nasa_donki",
            source_name="NASA DONKI",
            limit_desc="1000 / hour",
            ttl_seconds=60,
            guard_key="test_deg",
            fetcher=_fail,
        )
    )
    assert res["meta"]["source"] == "snapshot"
    by_name_after = {s["name"]: s for s in api_client.source_statuses()}
    assert by_name_after["NASA DONKI"]["status"] == "degraded"
    BREAKER.reset("test_deg")

