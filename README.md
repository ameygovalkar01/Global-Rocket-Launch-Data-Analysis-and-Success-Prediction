# 🚀 Global Rocket Launch Analytics & Success Prediction

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Render](https://img.shields.io/badge/Deployed%20on-Render-46E3B7?logo=render&logoColor=white)](https://render.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-19%20passing-brightgreen)](backend/tests)

> **Historical orbital launch explorer (1957–2026)**, **failure-risk classifier**, and **rate-guarded live space telemetry proxy** — all in a single FastAPI deployment with zero database.

---

## 🌐 Live Demo

**🔗 [https://global-rocket-launch-data-analysis-and.onrender.com](https://global-rocket-launch-data-analysis-and.onrender.com)**

| Page | Description |
|------|-------------|
| 🏠 **Home** | KPI dashboard, next launch countdown, ISS live tracker, annual cadence chart |
| 🌍 **Global Explorer** | Filter 7,468 launches by year, country, org, outcome; CSV export |
| ⚖️ **Compare** | Benchmark 2–4 agencies side-by-side (cadence + reliability) |
| 🔮 **Predict** | ML success probability with factor-impact breakdown & what-if scenarios |
| 🚀 **SpaceX** | Falcon 1/9/Heavy specs, pad stats, booster reuse charts (archived) |
| 📅 **Next Launches** | Worldwide upcoming/recent missions with live T-minus countdowns |
| 🛰️ **Space Today** | NASA APOD, near-Earth asteroids, solar flares, ISS map & crew |
| 📊 **Performance** | ROC/PR curves, confusion matrix, feature importance, failure-class metrics |
| ℹ️ **About** | API health matrix, rate limits, tech stack, project snapshot |

---

## 🎯 Why This Exists

Launch analytics projects usually break in one of two ways:

| Problem | This Project's Solution |
|---------|------------------------|
| **Future schedules pollute historical rates** | Strict separation: `data/launches_clean.csv` = **completed missions only** (7,468 rows, 1957–2026) |
| **Browsers hammer free APIs → 429 errors** | Server-side **TTLCache + RateLimiter + CircuitBreaker** with disk snapshot fallbacks |

---

## ✨ Key Features

### 📈 Historical Archive (`data/launches_clean.csv`)
- **7,468** completed orbital/deep-space launches (1957-10-04 → 2026-12-07)
- **508 failures** (6.80% failure rate)
- **72 organisations** via GCAT `parent_org` groupings
- **22 countries** with flag resolution

### 🛰️ Live Telemetry (7 External APIs)
| Source | Endpoints | Fallback |
|--------|-----------|----------|
| Launch Library 2 v2.3.0 | Upcoming, Recent, Next | `data/snapshots/launches_*.json` |
| NASA APOD / NeoWs / DONKI | APOD, Asteroids, Flares | `data/snapshots/nasa_*.json` |
| ISS Position & Crew | Live orbit + crew roster | `data/snapshots/iss_*.json` |
| SpaceX v4 (archived) | Rockets, Launches, Landings | `data/snapshots/spacex_*.json` |

### 🤖 ML Failure-Risk Classifier
- **Algorithm**: Random Forest (selected via TimeSeriesSplit CV)
- **Features**: 8 strictly past-only, leak-free features (Laplace-smoothed)
- **Target**: Failure = positive class (partial + prelaunch failures included)
- **Split**: Chronological 80/20 (train: 1957–2020, test: 2020–2026)
- **Metrics (test set)**: PR-AUC **0.354**, ROC-AUC **0.874**, F1 **0.446**

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Browser["🌐 Browser (9 HTML/JS pages)"] -->|GET / & /api/*| FastAPI["⚡ FastAPI (backend/main.py)"]
    FastAPI -->|Analytics & /api/predict| ML["🧠 In-memory DataFrame + joblib Random Forest"]
    FastAPI -->|Live & Space Routes| Services["🛡️ TTLCache + RateLimiter + CircuitBreaker"]
    Services -->|Fresh / Guarded| Upstream["☁️ Upstream APIs (LL2, NASA, ISS, Corquaid)"]
    Services -->|Write on success / Read on fallback| Snapshots["💾 data/snapshots/*.json"]
```

### Design Decisions

| Question | Decision | Rationale |
|----------|----------|-----------|
| **Why no database?** | CSV in RAM (`~201 MB` RSS) | Avoids DB provisioning/migrations on Render free tier; CSV updates require restart + retrain |
| **Why separate upcoming launches?** | Different data quality | LL2 upcoming = unverified `Go`/`TBC` states; mixing would leak labels into historical metrics |

---

## 📋 External Feeds & Fallback Matrix

| Feed | Primary → Fallback | Cache / Guard | Disk Snapshot |
|------|-------------------|---------------|---------------|
| **SpaceX API** | `api.spacexdata.com/v4` (archived 2024) | `snapshot_only=True` (24h) | `spacex_overview.json`, `spacex_launches.json`, `spacex_landings.json` |
| **Launch Library 2** | `ll.thespacedevs.com/2.3.0/launches/upcoming\|previous` | 30m/60m TTL, 12/h guard | `launches_upcoming.json`, `launches_recent.json` |
| **NASA APOD** | `api.nasa.gov/planetary/apod` → `nasa.gov/feeds/iotd-feed/` → `images-api.nasa.gov` | 6h TTL, 24/h guard | `nasa_apod.json` |
| **NASA NeoWs** | `api.nasa.gov/neo/rest/v1/feed` (7-day) | 6h TTL, 24/h guard | `nasa_asteroids.json` |
| **NASA DONKI** | `api.nasa.gov/DONKI/FLR` (30-day) | 6h TTL, 24/h guard | `nasa_flares.json` |
| **ISS Position** | `api.wheretheiss.at` (4.5s, 0 retries) → `open-notify.org` (3.5s) | 5s TTL, 120/m guard | `iss_position.json` |
| **ISS Crew** | `corquaid.github.io/people-in-space.json` → LL2 expeditions | 6h TTL, 20/h + 12/h LL2 | `iss_crew.json` |

**Health States** (via `GET /api/health`): `idle` → `live`/`cached` → `degraded` (circuit breaker open after 3 failures, 10m cooldown).

---

## 🤖 Model & Evaluation

### Training Pipeline (`backend/ml/train.py`)
- **Split**: Chronological 80/20 on `date` (train: 5,974 rows, test: 1,494 rows)
- **CV**: 4-fold `TimeSeriesSplit` maximizing failure-class PR-AUC
- **Threshold**: Tuned on validation folds for max F1 (selected: **0.525**)

### Leak-Free Features (8 past-only)
| Feature | Description | Smoothing |
|---------|-------------|-----------|
| `org_recent_rate_10` | Org's last 10 launches success rate | Laplace k=5.0 |
| `org_success_rate` | Org's lifetime smoothed rate | Laplace k=5.0 |
| `rocket_success_rate` | Rocket's lifetime smoothed rate | Laplace k=5.0 |
| `site_success_rate` | Site's lifetime smoothed rate | Laplace k=5.0 |
| `country_success_rate` | **Launch site's country** rate (not org's) | Laplace k=5.0 |
| `global_recent_rate_50` | Global last 50 launches rate | — |
| `rocket_launches_so_far` | Rocket's cumulative launch count | — |
| `years_active` | Years since org's first launch | — |

> `include_year=False` beat `include_year=True` on both PR-AUC and ROC-AUC. See [DECISIONS.md](docs/DECISIONS.md).

### Test-Set Metrics (Failure = Positive Class)

| Model / Baseline | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|------------------|-----------|--------|-----|---------|--------|
| Baseline: always success | 0.000 | 0.000 | 0.000 | 0.500 | 0.038 |
| Baseline: low org rate | 0.328 | 0.351 | 0.339 | 0.846 | 0.259 |
| Logistic Regression | 0.281 | **0.597** | 0.382 | 0.885 | 0.257 |
| **Random Forest (selected)** | 0.378 | 0.544 | **0.446** | 0.874 | **0.354** |
| XGBoost | **0.426** | 0.404 | 0.414 | 0.847 | 0.310 |
| Soft-voting ensemble | 0.395 | 0.561 | 0.464 | **0.886** | 0.333 |

**Confusion Matrix** (threshold 0.525): `TN=1386`, `FP=51`, `FN=26`, `TP=31` (1,494 test launches)

---

## ⚠️ Honest Limitations

- **History ≠ physics** — Features are past track records only; no payload mass, weather, or telemetry inputs
- **Same-day calendar ties** — 1,073 duplicate dates without timestamps; row-order breaks ties
- **Pickled inference state** — `models/best_model.joblib` stores `build_inference_state()` from training time; CSV updates require re-running `python -m backend.ml.train`
- **Render free-tier resets** — Idle services sleep, clearing in-memory caches, rate limiters, and circuit breakers (disk snapshots persist)

---

## 🚀 Quickstart

```bash
# 1. Clone & setup
git clone https://github.com/<your-repo>/launch-analytics.git
cd launch-analytics

# 2. Virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Optional: NASA API key (defaults to DEMO_KEY)
cp .env.example .env  # add NASA_API_KEY if you have one

# 4. Run locally
uvicorn backend.main:app --reload
# Open http://localhost:8000 (Swagger UI at /docs)
```

### Development Commands

```bash
# Run all 19 offline-isolated tests
pytest backend/tests -v

# Retrain model & regenerate reports/
python -m backend.ml.train

# Refresh disk snapshots from upstream APIs
python backend/scripts/refresh_snapshots.py
```

---

## ☁️ Deploy on Render

| Setting | Value |
|---------|-------|
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
| **Environment Variable** | `NASA_API_KEY` (optional; defaults to `DEMO_KEY` with IOTD RSS fallback) |
| **Memory** | ~201 MB RSS (under 512 MB free-tier cap) |

---

## 📁 Project Layout

```text
launch-analytics/
├── backend/
│   ├── main.py                     # FastAPI app, static mount, no-store middleware
│   ├── config.py                   # Paths & env (NASA_API_KEY, LAUNCH_CSV_PATH)
│   ├── data/
│   │   ├── lookups.py              # 77 GCAT org + 21 country code mappings
│   │   └── loader.py               # @lru_cache CSV loader, parent_org resolution
│   ├── ml/
│   │   ├── features.py             # Past-only chronological features & inference state
│   │   ├── train.py                # TimeSeriesSplit CV, WITH/WITHOUT year comparison
│   │   └── predictor.py            # Startup model load, predict_launch(), predict_whatif()
│   ├── services/
│   │   ├── cache.py                # In-memory TTLCache
│   │   ├── rate_limit.py           # Hourly sliding-window RateLimiter
│   │   ├── circuit_breaker.py      # 3-failure / 10-min CircuitBreaker
│   │   └── api_client.py           # Unified external API wrapper + snapshot persistence
│   ├── routers/                    # analytics, predict, live, model, health
│   ├── scripts/                    # refresh_snapshots.py (runtime refresher)
│   └── tests/                      # 19 unit + API tests
├── frontend/
│   ├── *.html (9 pages)            # index, explorer, compare, predict, spacex, launches, today, performance, about
│   ├── css/style1.css              # Orbital Telemetry theme
│   ├── js/                         # app.js, art.js, sample.js, tw-config.js, pages/*.js
│   └── data/sample/                # {launches,external}.json (offline fallbacks)
├── data/
│   ├── launches_clean.csv          # 7,468 GCAT launches (1957–2026)
│   ├── raw/org_groups.csv          # GCAT org → parent_org mapping
│   └── snapshots/*.json            # Offline/rate-limited fallbacks
├── models/                         # best_model.joblib, meta.json
├── reports/                        # metrics.csv, curves.json, feature_importance.csv
├── scripts/                        # kaggle_to_json.py, extend_to_2026.py (build-time)
├── docs/                           # DECISIONS.md
├── .github/workflows/              # ci.yml, refresh-snapshots.yml
├── pyproject.toml                  # Pytest, Ruff, build config
└── requirements.txt                # Pinned deps (root for Render)
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| **Backend** | FastAPI, Uvicorn, Pydantic |
| **Data** | pandas, NumPy, joblib |
| **ML** | scikit-learn, XGBoost |
| **External APIs** | httpx (async, retries, timeouts) |
| **Frontend** | Vanilla JS (ESM), Tailwind CSS (CDN), Plotly.js, Leaflet |
| **Testing** | pytest, FastAPI TestClient |
| **CI/CD** | GitHub Actions |
| **Deploy** | Render (Free Tier) |

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- **GCAT** (Jonathan McDowell) — Historical launch catalog
- **Launch Library 2** (The Space Devs) — Upcoming/recent launch schedules
- **NASA Open APIs** — APOD, NeoWs, DONKI
- **ISS APIs** — `wheretheiss.at`, `open-notify.org`, Corquaid People in Space
- **SpaceX API v4** (archived) — Historical Falcon data