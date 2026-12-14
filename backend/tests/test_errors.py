"""Phase 1.3: centralized error-envelope tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

import backend.routers.analytics as an
import backend.services.api_client as ac
from backend.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_all_tiers_fail_returns_503_envelope(monkeypatch):
    monkeypatch.setattr(ac.CACHE, "get_fresh", lambda k: None)
    monkeypatch.setattr(ac.CACHE, "get", lambda k: None)
    monkeypatch.setattr(ac.BREAKER, "is_open", lambda k: True)  # fetcher never runs
    monkeypatch.setattr(ac, "read_disk_snapshot", lambda k: None)
    monkeypatch.setattr(ac, "_load_bundled_sample", lambda k: None)  # bundled tier missing too
    r = client.get("/api/iss/position")
    assert r.status_code == 503
    body = r.json()
    assert body["data"] is None
    assert body["meta"]["source"] == "error"
    assert body["meta"]["request_id"]
    assert "X-Request-ID" in r.headers


def test_live_fails_snapshot_ok_returns_200_source_snapshot(monkeypatch):
    monkeypatch.setattr(ac.CACHE, "get_fresh", lambda k: None)
    monkeypatch.setattr(ac.CACHE, "get", lambda k: None)
    monkeypatch.setattr(ac.BREAKER, "is_open", lambda k: True)
    monkeypatch.setattr(
        ac,
        "read_disk_snapshot",
        lambda k: (
            {"latitude": 1.0, "longitude": 2.0, "velocity_kmh": 27500.0, "altitude_km": 420.0},
            "2026-01-01T00:00:00Z",
            "Disk snapshot",
        ),
    )
    r = client.get("/api/iss/position")
    assert r.status_code == 200
    assert r.json()["meta"]["source"] == "snapshot"


def test_unhandled_exception_returns_500_without_stack_or_secret(monkeypatch):
    def boom():
        raise RuntimeError("secret-internals-boom")

    monkeypatch.setattr(an, "get_dataset", boom)
    r = client.get("/api/stats/summary")
    assert r.status_code == 500
    assert "Internal error" in r.text
    assert "secret-internals-boom" not in r.text
    assert "Traceback" not in r.text


def test_bad_query_param_returns_422_envelope():
    r = client.get("/api/history/launches", params={"page": 0})
    assert r.status_code == 422
    body = r.json()
    assert body["data"] is None
    assert "page" in body["meta"]["note"]
    assert body["meta"]["request_id"]
