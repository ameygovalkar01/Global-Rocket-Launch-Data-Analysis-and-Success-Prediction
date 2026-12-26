# 🚀 Global Rocket Launch Analytics & Success Prediction

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Render](https://img.shields.io/badge/Deployed%20on-Render-46E3B7?logo=render&logoColor=white)](https://render.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-67%20passing-brightgreen)](backend/tests)

> **Historical orbital launch explorer (1957–2026)**, **failure-risk classifier**, and **rate-guarded live space telemetry proxy** — all in a single FastAPI deployment with zero database.

---

## 🌐 Live Demo

**🔗** [https://global-rocket-launch-data-analysis-and.onrender.com](https://global-rocket-launch-data-analysis-and.onrender.com)

| Page | Description |
|------|-------------|
| 🏠 **Home** | KPI dashboard, next launch countdown, ISS live tracker, annual cadence chart |
| 🌍 **Global Explorer** | Filter 7,486 launches by year, country, org, outcome; CSV export |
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
| **Future schedules pollute historical rates** | Strict separation: `data/launches_clean.csv` = **completed missions only** (7,486 rows, 1957–2026), with live upstream data handled separately |
| **Browsers hammer free APIs → 429 errors** | Server-side **TTLCache + RateLimiter + CircuitBreaker** with disk snapshot fallbacks |

---

## ✨ Key Features

### 📈 Historical Archive (`data/launches_clean.csv`)
- **7,486** completed orbital/deep-space launches (1957-10-04 → 2026-12-26)
- **508 failures** (6.79% failure rate)
- **72 unique `parent_org` entries** via GCAT groupings
- **0 rejected final-status launches** in `data/ingest_rejects.csv`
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
- **Split**: Chronological 80/20 (train: 5,974 rows, test: 1,494 rows)
- **Metrics (test set)**: PR-AUC **0.3655**, ROC-AUC **0.8838**, F1 **0.4593**

### 🔄 Phase 3.1 Automated Ingestion Pipeline
- **`backend/scripts/ingest_launches.py`** — Core ingest script. Reads LL2 snapshots, maps via `backend.data.aliases`, resolves ambiguous providers/rockets/pads, writes mapped launches to `launches_clean.csv` and rejected entries to `ingest_rejects.csv`. Default dry-run mode lists changes without modifying files.
- **`backend/data/aliases.py`** — Shared name-mapping layer: `map_provider()`, `map_rocket()`, `map_pad()`, `map_status()`, and `normalize_name()`. Contains disambiguation tables for Rocket Lab (`RLABN`/`RLAB`), CASC (`CALT`/`SAST`), Soviet/Russian forces (`GKLS`), and Yellow Sea (`ECS`).
- **`backend/scripts/report_unmapped.py`** — Diagnostic tool that scans snapshot LL2 data and reports every provider/rocket/pad/status value that the alias layer cannot map, grouped by field with counts.
- **`.github/workflows/ingest-launches.yml`** — GitHub Actions workflow triggered manually or Mondays at 06:00 UTC. Runs `python -m backend.scripts.ingest_launches --apply` to persist mapped launches.

**How LL2 launches are mapped to GCAT standards:**
- **Rocket Lab**: `RLABN` (Mahia, NZ) or `RLABU` (MARS, US) grouped under `Rocket Lab (USA/NZ)`
- **CASC**: `CALT`/`SAST` grouped under `CASC (China)`
- **Soviet / Russian military**: `GKLS` code groups all Soviet/Russian military space forces
- **Yellow Sea / East China Sea**: `ECS` code for launch zone
- Optional `orbit` handling in `backend/schemas.py`

**How to run ingestion manually:**
```bash
# Dry-run: preview what would be written (default mode)
python -m backend.scripts.ingest_launches

# Apply: actually write to data/launches_clean.csv and data/ingest_rejects.csv
python -m backend.scripts.ingest_launches --apply
```

---

## 🎯 Why This Exists (expanded)

Launch analytics projects usually break in one of two ways:

| Problem | This Project's Solution |
|---------|------------------------|
| **Future schedules pollute historical rates** | Strict separation: `data/launches_clean.csv` = **completed missions only** (7,486 rows, 1957–2026), with live upstream data handled separately |
| **Browsers hammer free APIs → 429 errors** | Server-side **TTLCache + RateLimiter + CircuitBreaker** with disk snapshot fallbacks |

---

## How the Model Is Evaluated (Plain English)

- **Chronological 80/20 split**: The model trains on launches from 1957 up to 2020 (the first ~80% by date), and tests on the newest ~20% — launches from 2021–2026. This means a 1957 launch never grades the model, and a 2026 launch never leaks into training. This simulates real-world deployment: you'd train on historical data and then predict on future missions.

- **4-fold TimeSeriesSplit CV inside training**: Within the 5,974 training launches, the cross-validation loop holds out 4 different 20% chunks sequentially. Each fold both trains and validates, so the model is never evaluated on data it's "seen" in that fold. The best threshold (0.525) is selected from these validation folds to maximize F1 score.

- **Why PR-AUC is the primary metric**: Only about 3.8% of modern launches fail (partial or prelaunch). With such an imbalanced dataset, raw accuracy is misleading — a model that just says "success" for every launch would be 96% accurate but completely useless. PR-AUC evaluates performance specifically on the positive (failure) class across all possible thresholds, making it the right metric for this imbalanced failure-prediction problem.

---

## ✨ Key Features (continued)

### 📈 Historical Archive (`data/launches_clean.csv`)
- **7,486** completed orbital/deep-space launches (1957-10-04 → 2026-12-26)
- **508 failures** (6.79% failure rate)
- **72 unique `parent_org` entries** via GCAT groupings
- **0 rejected final-status launches** in `data/ingest_rejects.csv`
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
- **Split**: Chronological 80/20 (train: 5,974 rows, test: 1,494 rows)
- **Metrics (test set)**: PR-AUC **0.3655**, ROC-AUC **0.8838**, F1 **0.4593**

### 🔄 Phase 3.1 Automated Ingestion Pipeline
- **`backend/scripts/ingest_launches.py`** — Core ingest script. Reads LL2 snapshots, maps via `backend.data.aliases`, resolves ambiguous providers/rockets/pads, writes mapped launches to `launches_clean.csv` and rejected entries to `ingest_rejects.csv`. Default dry-run mode lists changes without modifying files.
- **`backend/data/aliases.py`** — Shared name-mapping layer: `map_provider()`, `map_rocket()`, `map_pad()`, `map_status()`, and `normalize_name()`. Contains disambiguation tables for Rocket Lab (`RLABN`/`RLAB`), CASC (`CALT`/`SAST`), Soviet/Russian forces (`GKLS`), and Yellow Sea (`ECS`).
- **`backend/scripts/report_unmapped.py`** — Diagnostic tool that scans snapshot LL2 data and reports every provider/rocket/pad/status value that the alias layer cannot map, grouped by field with counts.
- **`.github/workflows/ingest-launches.yml`** — GitHub Actions workflow triggered manually or Mondays at 06:00 UTC. Runs `python -m backend.scripts.ingest_launches --apply` to persist mapped launches.

**How LL2 launches are mapped to GCAT standards:**
- **Rocket Lab**: `RLABN` (Mahia, NZ) or `RLABU` (MARS, US) grouped under `Rocket Lab (USA/NZ)`
- **CASC**: `CALT`/`SAST` grouped under `CASC (China)`
- **Soviet / Russian military**: `GKLS` code groups all Soviet/Russian military space forces
- **Yellow Sea / East China Sea**: `ECS` code for launch zone
- Optional `orbit` handling in `backend/schemas.py`

**How to run ingestion manually:**
```bash
# Dry-run: preview what would be written (default mode)
python -m backend.scripts.ingest_launches

# Apply: actually write to data/launches_clean.csv and data/ingest_rejects.csv
python -m backend.scripts.ingest_launches --apply
```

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
| Baseline: always success | 0.000 | 0.000 | 0.000 | 0.500 | 0.0381 |
| Baseline: low org rate | 0.3279 | 0.3509 | 0.3390 | 0.8472 | 0.2594 |
| Logistic Regression | 0.2787 | **0.5965** | 0.3799 | 0.8855 | 0.2587 |
| **Random Forest (selected)** | 0.3974 | 0.5439 | **0.4593** | 0.8838 | **0.3655** |
| XGBoost | **0.3898** | 0.4035 | 0.3966 | 0.8393 | 0.3134 |
| Soft-voting ensemble | 0.3596 | 0.5614 | 0.4384 | **0.8869** | 0.3354 |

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
# 1. Clone &setup
git clone https://github.com/ameygovalkar01/Global-Rocket-Launch-Data-Analysis-and-Success-Prediction.git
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
# Run all 67 offline-isolated tests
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
│   │   ├── aliases.py              # LL2 → GCAT name-mapping layer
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
│   ├── scripts/                    # ingest_launches.py, report_unmapped.py
│   ├── tests/                      # 67 unit + API tests
│   └── schemas.py                  # Pydantic models for API / ingestion
├── frontend/
│   ├── *.html (9 pages)            # index, explorer, compare, predict, spacex, launches, today, performance, about
│   ├── css/style1.css              # Orbital Telemetry theme
│   ├── js/                         # app.js, art.js, sample.js, tw-config.js, pages/*.js
│   └── data/sample/                # {launches,external}.json (offline fallbacks)
├── data/
│   ├── launches_clean.csv          # 7,486 GCAT launches (1957–2026)
│   ├── raw/org_groups.csv          # GCAT org → parent_org mapping
│   └── snapshots/*.json            # Offline/rate-limited fallbacks
├── models/
│   ├── best_model.joblib           # Trained Random Forest model
│   └── meta.json                     # Model metadata
├── reports/
│   ├── metrics.csv                   # Model metrics
│   ├── curves.json                   # PR/ROC curves
│   └── feature_importance.csv      # Feature importance rankings
├── scripts/                        # kaggle_to_json.py, extend_to_2026.py (build-time)
├── docs/                           # DECISIONS.md
├── .github/workflows/
│   ├── ci.yml                       # CI pipeline
│   └── ingest-launches.yml        # Phase 3.1: automated ingestion
│   └── refresh-snapshots.yml      # Snapshot refresh scheduler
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