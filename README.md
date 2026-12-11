# Global Rocket Launch Analytics & Success Prediction

Historical orbital launch explorer (1957–2026), failure-risk classifier, and rate-guarded live space telemetry proxy in a single FastAPI deployment with zero database.

- **Live Demo:** https://global-rocket-launch-data-analysis-and.onrender.com
- **Preview:**

![Dashboard preview](docs/preview.png)

---

## Why This Exists

Launch analytics projects usually break in one of two ways: they either mix unverified future schedules into historical success rates, or they let the browser hammer free space APIs until `DEMO_KEY` and Launch Library 2 return `429`.

This repo keeps the two worlds strictly separated:
1. **Historical archive (`data/launches_clean.csv`):** 7,468 completed orbital and deep-space attempts (`1957-10-04` to `2026-12-07`, 508 failures = `6.80%`) with GCAT `parent_org` groupings (`72` organisations, `22` countries).
2. **Live external telemetry (`backend/services/`):** Server-side cached, rate-guarded, and circuit-broken wrappers over Launch Library 2 `v2.3.0`, NASA feeds, ISS tracking, and archived SpaceX v4 data, with disk snapshots in `data/snapshots/*.json`.

---

## Pages & Features

All 9 pages share the dark Orbital Telemetry UI (`frontend/css/style1.css`, `frontend/js/tw-config.js`, Tailwind CDN + Plotly + Leaflet, no build step) and `frontend/js/app.js`:

| Page | Path | What You Can Do & Main UI Elements | Data Source |
| :--- | :--- | :--- | :--- |
| **Home** | `index.html` (`home.js`) | Animated rocket hero (`art.js`), 4 odometer KPI counters, top-8 agencies strip, next launch flip-countdown (`NET (UTC)`), ISS Zarya SVG tracker (40-point trail, 5s sequential polling, `Updated (UTC)`), annual cadence chart with peak callout, 8 console links | CSV (`/api/stats/summary`, `/api/organisations`, `/api/charts/launches-per-year`), model (`/api/model/meta`), live feeds (`/api/launches/next`, `/api/iss/position`) |
| **Global Explorer** | `explorer.html` (`explorer.js`) | Filter by dual year sliders (`1957–2026`), country, organisation, outcome (`All`/`Success`/`Failure`), and text search (`rocket, site…`); stacked annual bar chart, 5-year rolling success curve, top-10 rockets & top-8 countries bars, 72-org leaderboard, paginated mission table (`15`/page, mobile cards), CSV download (up to 5,000 rows) | CSV (`/api/organisations`, `/api/countries`, `/api/charts/*`, `/api/history/launches`) |
| **Compare** | `compare.html` (`compare.js`) | Pick 2–4 providers (top 30 chips shown by default + `#org-q` search across all 72), 4 comparison cards (launches, success %, active span, top rocket), dual Plotly line charts (annual cadence & success rate with `connectgaps: false`) | CSV (`/api/organisations`, `/api/compare`) |
| **Predict** | `predict.html` (`predict.js`) | Search & pick organisation (top 30 by default + `#org-q`, defaults to `SpaceX (USA)`), cascading rocket & launch site selects, launch year input; SVG semicircle probability gauge, `High`/`Medium`/`Low` confidence pill, 3 track-record cards, counterfactual factor-impact bars, What-If sensitivity table | CSV options (`/api/predict/options`), joblib Random Forest (`POST /api/predict`, `POST /api/predict/whatif`) |
| **SpaceX** | `spacex.html` (`spacex.js`) | Archive Notice linking 2026 records to Explorer/Compare/Predict & Next Launches; `Falcon 1`/`9`/`Heavy` spec cards, annual launch timeline, launch pad bar chart, booster landing attempts vs landed vs reused chart | Static snapshots (`/api/spacex/overview`, `/api/spacex/launches`, `/api/spacex/landings`) |
| **Next Launches** | `launches.html` (`launches.js`) | Switch `Upcoming` / `Recently launched` tabs, filter by dynamic provider chips, inspect mission cards with `T-MINUS` / `T-PLUS` live countdowns, status pills, pad, target orbit, and `NET (UTC)` | LL2 `v2.3.0` + snapshots (`/api/launches/upcoming`, `/api/launches/recent`) |
| **Space Today** | `today.html` (`today.js`) | NASA picture & plain-text caption, Leaflet ISS map (Esri World Dark Gray Base tiles, 80-point trail, 5s polling, position/altitude/speed tiles, crew count & names), weekly Near-Earth Asteroids table (`Hazardous`/`Safe`), 30-day Solar Flares list (`X`/`M`/`C` pills) | Live/cache/snapshot (`/api/nasa/apod`, `/api/nasa/asteroids`, `/api/nasa/flares`, `/api/iss/position`, `/api/iss/crew`) |
| **Performance** | `performance.html` (`performance.js`) | Imbalance notice, failure-class Models & Baselines table sorted by PR-AUC (`BEST PR-AUC` tag, `#split` metadata with `threshold: 0.525`), ROC & PR curves, 2×2 confusion matrix (`TN`/`FP`/`FN`/`TP`), feature importance bars | Offline reports & model meta (`/api/model/meta`, `/api/model/metrics`, `/api/model/curves`, `/api/model/importance`) |
| **About** | `about.html` (`about.js`) | External API Health Matrix (`Source`, `Status`, `Mode`, `Last updated`, `Rate limit`, `X / 7 APIs Healthy`), active pipeline/fallback description noting GCAT groupings, tech stack pills, Project Snapshot KPIs | Health & metadata (`/api/health`, `/api/stats/summary`, `/api/model/meta`) |

**Shared UI & resilience (`frontend/js/app.js`, `frontend/js/sample.js`, `backend/main.py`):**
- Responsive shell: desktop top nav (`xl`), collapsible mobile menu (`#mm`), mobile 5-slot bottom bar, `Data through 2026 • Versioned archive` chip, and connection pill (`LIVE` / `KAGGLE` / `SAMPLE`).
- Formatting & UX: HTML escaping (`esc`), locale numbers (`num`), percentages (`pct`), UTC timestamps (`utc`), age pills (`<60s` in `s ago`, then `min ago` / `h ago`), 1s global countdown ticker (`tick`), source badges (`Live`, `Cached …`, `Snapshot`, `Unavailable`), skeleton loaders, toast errors, and `Cache-Control: no-store` on static `.html`/`.js`/`.css`.
- Offline fallback: if `/api/health` is unreachable, `app.js` delegates `api()` transparently to `sample.js` (`frontend/data/kaggle/launches.json` → `frontend/data/sample/*`).

---

## Architecture

```mermaid
flowchart LR
    B["Browser (9 HTML/JS pages)"] -->|"GET / & /api/*"| F["FastAPI (backend/main.py)"]
    F -->|"Analytics & /api/predict"| D["In-memory DataFrame (loader.py + lookups.py) & joblib Random Forest"]
    F -->|"Live & Space Routes"| C["TTLCache + RateLimiter + CircuitBreaker (api_client.py)"]
    C -->|"Fresh / Guarded"| U["Upstream APIs (LL2 v2.3.0, NASA, ISS, Corquaid)"]
    C -->|"Write on success / Read on fallback"| S["data/snapshots/*.json"]
```

### Design Choices: Why No Database & Why Upcoming Launches Stay Separate

| Question | Decision & Trade-off |
| :--- | :--- |
| **Why no database?** | `data/launches_clean.csv` (`988 KB`, `7,468` rows) fits in RAM (`~201 MB` RSS total for FastAPI + pandas + scikit-learn). Loading once via `@lru_cache` avoids DB provisioning/migrations on Render's free tier; the trade-off is that CSV updates require a process restart and model retrain. |
| **Why not append upcoming LL2 launches to `launches_clean.csv`?** | `launches_clean.csv` uses GCAT `parent_org` codes and confirmed binary `failed` (`0`/`1`) outcomes. LL2 `v2.3.0` upcoming schedules have unverified `Go`/`TBC`/`TBD` states and different agency strings; keeping them in `TTLCache` + `data/snapshots/` protects historical reliability metrics and prevents label leakage. |

---

## External Feeds & Fallbacks

| Matrix Row (`_SOURCE_STATUS`) | Upstream Primary → Secondary Fallback | Cache TTL / Guard | Disk Fallback (`data/snapshots/`) |
| :--- | :--- | :--- | :--- |
| **SpaceX API** | `api.spacexdata.com/v4` *(archived since 2024; static-only at runtime)* | `snapshot_only=True` (`24h` mem) | `spacex_overview.json`, `spacex_launches.json`, `spacex_landings.json` |
| **Launch Library 2** | `ll.thespacedevs.com/2.3.0/launches/upcoming/` & `launches/previous/` | `30m` / `60m` TTL, shared `12/h` guard (no `4xx` retry) | `launches_upcoming.json`, `launches_recent.json` |
| **NASA APOD** | `api.nasa.gov/planetary/apod` (`4s` timeout) → `nasa.gov/feeds/iotd-feed/` → `images-api.nasa.gov` | `6h` TTL, `24/h` `nasa` guard | `nasa_apod.json` |
| **NASA NeoWs** | `api.nasa.gov/neo/rest/v1/feed` (`7`-day window) | `6h` TTL, `24/h` `nasa` guard | `nasa_asteroids.json` |
| **NASA DONKI** | `api.nasa.gov/DONKI/FLR` (`30`-day lookback) | `6h` TTL, `24/h` `nasa` guard | `nasa_flares.json` |
| **ISS position** | `api.wheretheiss.at/v1/satellites/25544` (`4.5s`, `0` retries) → `open-notify.org/iss-now.json` (`3.5s`) | `5s` TTL, `120/m` guard *(sin/cos estimate if all offline)* | `iss_position.json` |
| **ISS Crew (People in Space)** | `corquaid.github.io/.../people-in-space.json` (`iss: true`) → LL2 `v2.3.0/expeditions/?is_active=true&space_station=4&mode=detailed` | `6h` TTL, `20/h` + shared `12/h` LL2 guard | `iss_crew.json` |

*(Backend also exposes `GET /api/news` via `api.spaceflightnewsapi.net/v4/articles/`, excluded from the 7-row About health matrix.)*

**How About distinguishes states (`GET /api/health`):** Opening About never triggers upstream HTTP calls. At startup, `SpaceX API` (`snapshot_only=True`) starts as `status="ok"`, while the other 6 feeds start as `status="idle"` (`mode="snapshot"`). Once a feed's route is visited: a fresh fetch sets `Live` (`iss_position`) or `Cached` (`cache`), whereas an upstream error, rate-guard rejection, or open circuit breaker (`3` consecutive failures → `10m` cooldown) falls back to `data/snapshots/*.json` and marks the row `status="degraded"`.

---

## Model & Evaluation

- **Training & split ([backend/ml/train.py](backend/ml/train.py)):** Chronological `80 / 20` split on `date` (`train`: `5,974` rows, `1957-10-04`–`2020-07-23`, `7.55%` failed; `test`: `1,494` rows, `2020-07-23`–`2026-12-07`, `3.82%` failed). Hyperparameters and the binary decision threshold are tuned inside `X_train` via 4-fold `TimeSeriesSplit` CV maximizing failure-class PR-AUC / F1.
- **Leak-free features ([backend/ml/features.py](backend/ml/features.py)):** 8 strictly past-only features (`include_year=False` beat `include_year=True` on both PR-AUC and ROC-AUC; see [DECISIONS.md](DECISIONS.md)): `org_recent_rate_10` (over `parent_org`), `org_success_rate`, `rocket_success_rate`, `site_success_rate`, `country_success_rate`, `global_recent_rate_50`, `rocket_launches_so_far`, and `years_active`, all Laplace-smoothed toward `0.90` (`k=5.0`).
- **Inference parity ([backend/ml/predictor.py](backend/ml/predictor.py)):** Uses the exact same smoothing prior and resolves `country_success_rate` from the **launch site's country first** (`(sit_rec or org_rec or {})`) rather than the organisation's home country.
- **Test-set metrics (failure = positive class, [reports/metrics.csv](reports/metrics.csv)):**

| Model / Baseline | Precision | Recall | F1 | ROC-AUC | PR-AUC |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Baseline: always success | 0.000 | 0.000 | 0.000 | 0.500 | 0.038 |
| Baseline: low org rate | 0.328 | 0.351 | 0.339 | 0.846 | 0.259 |
| Logistic Regression | 0.281 | **0.597** | 0.382 | 0.885 | 0.257 |
| **Random Forest (selected)** | 0.378 | 0.544 | 0.446 | 0.874 | **0.354** |
| XGBoost | **0.426** | 0.404 | 0.414 | 0.847 | 0.310 |
| Soft-voting ensemble | 0.395 | 0.561 | **0.464** | **0.886** | 0.333 |

- **Confusion matrix ([reports/curves.json](reports/curves.json)) at `threshold: 0.525`:** `TN = 1386`, `FP = 51`, `FN = 26`, `TP = 31` (`1,494` test launches).

---

## Honest Limitations

- **History ≠ physics:** Features summarize past track records (`org`, `rocket`, `site`, `country`, recent global rate)—there are no payload mass, weather, upper-level wind, or vehicle telemetry inputs.
- **Same-day calendar ties:** `launches_clean.csv` has `YYYY-MM-DD` dates (`1,073` duplicate dates) without launch timestamps; `build_training_features()` updates row-by-row in sorted order, so a later row on the same day sees an earlier row on that day.
- **Pickled inference state:** `models/best_model.joblib` stores `build_inference_state()` from training time (`7,468` rows through `2026-12-07`). Updating `launches_clean.csv` requires re-running `python -m backend.ml.train`.
- **Render free-tier resets:** Idle services sleep and reset ephemeral filesystem/memory state, clearing `TTLCache`, `RateLimiter`, `CircuitBreaker`, and any runtime snapshot writes back to the committed `data/snapshots/*.json` files.

---

## Quickstart & Tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                # optional: set NASA_API_KEY (defaults to DEMO_KEY)
.venv/bin/uvicorn backend.main:app --reload
```

Open `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`).

```bash
# Run all 19 offline-isolated unit & API tests
.venv/bin/pytest -v

# Retrain model & regenerate reports/
.venv/bin/python -m backend.ml.train

# Refresh disk snapshots from upstream APIs
.venv/bin/python scripts/refresh_snapshots.py
```

---

## Deploy on Render

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variable:** `NASA_API_KEY` *(optional; defaults to `DEMO_KEY` with NASA IOTD RSS fallback)*
- **Memory:** Measured ~`201 MB` RSS serving requests with pre-committed `models/best_model.joblib` (`1.7 MB`), under Render's `512 MB` free-tier cap.

---

## Project Layout

```text
launch-analytics/
├── backend/
│   ├── main.py                     FastAPI app, no-store static middleware, static mount
│   ├── config.py                   Paths & env loading (NASA_API_KEY, LAUNCH_CSV_PATH)
│   ├── data/
│   │   ├── lookups.py              77 GCAT org mappings & 21 country code mappings
│   │   └── loader.py               @lru_cache CSV loader, parent_org resolution, filters
│   ├── ml/
│   │   ├── features.py             Past-only chronological features & inference state
│   │   ├── train.py                TimeSeriesSplit CV, tuning, WITH/WITHOUT year check
│   │   └── predictor.py            Startup model load, predict_launch(), predict_whatif()
│   ├── services/
│   │   ├── cache.py                In-memory TTLCache
│   │   ├── rate_limit.py           Hourly sliding-window RateLimiter
│   │   ├── circuit_breaker.py      3-failure / 10-minute CircuitBreaker
│   │   └── api_client.py           Unified external API wrapper & snapshot persistence
│   └── routers/                    analytics.py, predict.py, live.py, model.py, health.py
├── frontend/
│   ├── *.html (9 pages)            index, explorer, compare, predict, spacex, launches, today, performance, about
│   ├── css/style1.css              Orbital Telemetry theme styles
│   ├── js/                         app.js, art.js, sample.js, tw-config.js, pages/*.js
│   └── data/                       kaggle/launches.json & sample/{launches,external}.json
├── data/
│   ├── launches_clean.csv          7,468 GCAT launches (1957–2026)
│   ├── raw/org_groups.csv          GCAT organisation -> parent_org mapping
│   └── snapshots/*.json            Saved snapshots for offline/rate-limited fallback
├── models/                         best_model.joblib, meta.json
├── reports/                        metrics.csv, curves.json, feature_importance.csv
├── scripts/                        kaggle_to_json.py, extend_to_2026.py, refresh_snapshots.py
├── tests/                          test_api.py, test_ml.py, test_services.py (19 tests)
├── Dockerfile                      Python 3.12-slim container (trains model at build time)
├── DECISIONS.md                    Recorded ML & API engineering choices
└── requirements.txt                Pinned Python dependencies
```
