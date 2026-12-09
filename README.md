# Global Rocket Launch Analytics & Success Prediction

    launch-analytics/
    |-- backend/
    |   |-- main.py                  FastAPI app (/api/* + serves frontend/ at /)
    |   |-- config.py                Paths and environment variables
    |   |-- data/
    |   |   |-- lookups.py           GCAT organisation & country code mappings
    |   |   `-- loader.py            Loads & caches data/launches_clean.csv
    |   |-- ml/
    |   |   |-- features.py          Leak-free chronological feature engineering
    |   |   |-- train.py             TimeSeriesSplit CV, tuning, WITH/WITHOUT year comparison
    |   |   `-- predictor.py         Startup model load, predict(), what-if, factor impact
    |   |-- services/
    |   |   |-- cache.py             In-memory TTL cache
    |   |   |-- rate_limit.py        Per-API hourly call budgets (e.g. LL2 12/hour)
    |   |   |-- circuit_breaker.py   Trips after 3 failures for 10 minutes
    |   |   `-- api_client.py        Unified external API wrapper + disk snapshots
    |   `-- routers/                 29 /api endpoints (analytics, predict, live, model, health)
    |-- frontend/                    9-page UI (HTML/Tailwind CDN/Plotly/Leaflet)
    |-- data/
    |   |-- launches_clean.csv       7,468 GCAT orbital & deep-space launches (1957-2026)
    |   `-- snapshots/               Disk snapshots for external APIs
    |-- models/                      best_model.joblib, meta.json
    |-- reports/                     metrics.csv, curves.json, feature_importance.csv
    |-- scripts/                     refresh_snapshots.py, kaggle_to_json.py
    |-- tests/                       pytest suite (data, features/leakage, services, 29 routes)
    |-- Dockerfile
    |-- DECISIONS.md
    `-- .github/workflows/           ci.yml, refresh-snapshots.yml

## Setup & Run Locally
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                # optional: set NASA_API_KEY (defaults to DEMO_KEY)
.venv/bin/python -m backend.ml.train
.venv/bin/uvicorn backend.main:app --reload
```
Open http://localhost:8000 (serves `frontend/` at `/` and all 29 endpoints under `/api`).

## Environment Variables
- `NASA_API_KEY`: NASA Open API key for APOD, NeoWs, and DONKI (falls back to `DEMO_KEY`).
- `LAUNCH_CSV_PATH`: Optional custom CSV override (defaults to `data/launches_clean.csv`).

## Refresh Snapshots & Retrain
```bash
.venv/bin/python scripts/refresh_snapshots.py
.venv/bin/python -m backend.ml.train
```

## Run Tests
```bash
.venv/bin/pytest -v
```

## Docker
```bash
docker build -t launch-analytics .
docker run -p 8000:8000 -e NASA_API_KEY=DEMO_KEY launch-analytics
```
# Global-Rocket-Launch-Data-Analysis-and-Success-Prediction
