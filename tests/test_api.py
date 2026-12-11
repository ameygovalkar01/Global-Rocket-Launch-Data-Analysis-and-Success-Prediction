"""End-to-end tests for all 29 FastAPI endpoints consumed by the 9-page frontend."""
from __future__ import annotations

from urllib.parse import quote

from fastapi.testclient import TestClient

from backend.main import app
from backend.services import api_client


def _assert_envelope(resp):
    assert resp.status_code == 200
    body = resp.json()
    assert "data" in body and "meta" in body
    assert body["meta"]["source"] in {"live", "cache", "snapshot"}
    assert "fetched_at" in body["meta"]
    assert "age_seconds" in body["meta"]
    return body["data"]


def test_frontend_static_and_health():
    with TestClient(app) as client:
        html = client.get("/")
        assert html.status_code == 200
        assert "Rocket Launch" in html.text

        css = client.get("/css/style1.css")
        assert css.status_code == 200

        cmp_js = client.get("/js/pages/compare.js")
        assert cmp_js.status_code == 200
        assert "slice(0,30)" in cmp_js.text and "org-q" in cmp_js.text

        pred_js = client.get("/js/pages/predict.js")
        assert pred_js.status_code == 200
        assert "slice(0,30)" in pred_js.text and "org-q" in pred_js.text

        spacex_js = client.get("/js/pages/spacex.js")
        assert spacex_js.status_code == 200
        assert "CSV dataset" in spacex_js.text
        assert spacex_js.headers.get("cache-control") == "no-store, max-age=0"

        about_js = client.get("/js/pages/about.js")
        assert about_js.status_code == 200
        assert "Batch A2" not in about_js.text and "Amey Govalkar" not in about_js.text

        health = _assert_envelope(client.get("/api/health"))
        assert health["model"] == "ok"
        assert len(health["sources"]) == 7
        assert all(s["name"] != "Spaceflight News" for s in health["sources"])


def test_own_data_analytics_and_compare_endpoints():
    with TestClient(app) as client:
        summary = _assert_envelope(client.get("/api/stats/summary"))
        assert summary["launches"] == 7468
        assert summary["organisations"] == 72
        assert 0.90 < summary["success_rate"] < 0.96

        hist = _assert_envelope(client.get("/api/history/launches?page=1&size=5&outcome=success"))
        assert hist["size"] == 5
        assert len(hist["rows"]) <= 5
        assert all(r["outcome"] == "Success" for r in hist["rows"])

        csv_resp = client.get("/api/history/launches?org=" + quote("SpaceX (USA)") + "&format=csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "SpaceX (USA)" in csv_resp.text

        yearly = _assert_envelope(client.get("/api/charts/launches-per-year?y0=2010&y1=2020"))
        assert len(yearly["years"]) == len(yearly["success"]) == len(yearly["failure"])

        trend = _assert_envelope(client.get("/api/charts/success-trend"))
        assert len(trend["years"]) == len(trend["rate"])

        rockets = _assert_envelope(client.get("/api/charts/rockets"))
        assert 1 <= len(rockets) <= 10

        countries = _assert_envelope(client.get("/api/countries"))
        assert countries[0]["country"] in {"United States", "Soviet Union"}

        orgs = _assert_envelope(client.get("/api/organisations"))
        assert len(orgs) == 72
        assert any(o["name"] == "SpaceX (USA)" for o in orgs)

        one = _assert_envelope(client.get("/api/organisations/" + quote("Arianespace / ESA (Europe)", safe="")))
        assert one["name"] == "Arianespace / ESA (Europe)"

        cmp_data = _assert_envelope(
            client.get("/api/compare?orgs=" + quote("SpaceX (USA),Arianespace / ESA (Europe)"))
        )
        assert len(cmp_data) == 2
        assert "series" in cmp_data[0]


def test_predict_and_model_endpoints():
    with TestClient(app) as client:
        opts = _assert_envelope(client.get("/api/predict/options"))
        org = "SpaceX (USA)" if "SpaceX (USA)" in opts["orgs"] else opts["orgs"][0]
        rocket = opts["rockets"][org][0]
        site = opts["sites"][org][0]

        pred = _assert_envelope(
            client.post("/api/predict", json={"org": org, "rocket": rocket, "site": site, "year": 2026})
        )
        assert 0.0 < pred["p_success"] < 1.0
        assert "p_fail" in pred

        whatif = _assert_envelope(
            client.post("/api/predict/whatif", json={"org": org, "rocket": rocket, "site": site, "year": 2026})
        )
        assert len(whatif["rows"]) > 0

        meta = _assert_envelope(client.get("/api/model/meta"))
        assert "best_model" in meta

        metrics = _assert_envelope(client.get("/api/model/metrics"))
        assert len(metrics) == 6

        curves = _assert_envelope(client.get("/api/model/curves"))
        assert "roc" in curves and "pr" in curves and "confusion" in curves

        imp = _assert_envelope(client.get("/api/model/importance"))
        assert len(imp) >= 8


def test_all_external_wrapper_endpoints_with_offline_fallback(monkeypatch):
    api_client.CACHE.clear()
    api_client.BREAKER.reset()
    api_client.RATE_LIMITER.reset()

    async def _fail_http(*_args, **_kwargs):
        raise RuntimeError("offline test mode")

    monkeypatch.setattr(api_client, "_get_json", _fail_http)
    monkeypatch.setattr(api_client, "_get_text", _fail_http)
    monkeypatch.setattr(api_client, "write_disk_snapshot", lambda *_a, **_kw: None)

    with TestClient(app) as client:
        assert _assert_envelope(client.get("/api/launches/next")) is not None
        assert len(_assert_envelope(client.get("/api/launches/upcoming"))) > 0
        assert len(_assert_envelope(client.get("/api/launches/recent"))) > 0
        iss = _assert_envelope(client.get("/api/iss/position"))
        assert "latitude" in iss and "longitude" in iss
        crew = _assert_envelope(client.get("/api/iss/crew"))
        assert "count" in crew
        apod = _assert_envelope(client.get("/api/nasa/apod"))
        assert "title" in apod
        assert len(_assert_envelope(client.get("/api/nasa/asteroids"))) > 0
        flares = _assert_envelope(client.get("/api/nasa/flares"))
        assert len(flares) > 0 and "net" in flares[0]
        assert len(_assert_envelope(client.get("/api/spacex/overview"))) > 0
        spx_l = _assert_envelope(client.get("/api/spacex/launches"))
        assert "pads" in spx_l
        spx_land = _assert_envelope(client.get("/api/spacex/landings"))
        assert "reused" in spx_land
        news = _assert_envelope(client.get("/api/news"))
        assert isinstance(news, list) and len(news) > 0
