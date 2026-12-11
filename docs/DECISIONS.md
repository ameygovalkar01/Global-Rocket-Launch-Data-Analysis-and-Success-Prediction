# Engineering Decisions & Implementation Notes

## 1. Missing or Generated Inputs
- **`data/raw/sites_raw.csv`**: Not present in the workspace (`data/raw/` only had `.gitkeep` before adding `org_groups.csv`). `backend/data/loader.py` uses `site_name` and `country_code` directly from `data/launches_clean.csv` (falling back to `"Unknown"` for the single row missing `site_name` and `country_code`, `2021-U01`).
- **`data/raw/org_groups.csv` & `parent_org`**: Saved `org_groups.csv` to `data/raw/org_groups.csv` and replaced `data/launches_clean.csv` with the updated CSV containing `parent_org` (72 grouped organisations instead of 133 raw GCAT codes).
- **`frontend/data/kaggle/launches.json`**: Regenerated directly from the updated `data/launches_clean.csv` using `parent_org` + `backend/data/lookups.py` so offline frontend fallback serves the same 7,468 GCAT launches (1957–2026).
- **`scripts/extend_to_2026.py`**: Left untouched and NOT executed, as `data/launches_clean.csv` already runs through 2026-12-07.

## 2. `parent_org` & GCAT Organisation/Country Lookups (`backend/data/loader.py`, `backend/data/lookups.py`)
- `backend/data/loader.py` reads `parent_org` (falling back to `organisation` if blank) as the canonical `org` column across all analytics, chart, comparison, and ML endpoints.
- Where `parent_org` still equals a raw GCAT code (such as `BLS`, `EXPACE`, `IRSA`, `MVS`, `NRL`, `ABMA`), `lookups.resolve_org()` maps it to a readable name; already-grouped names like `SpaceX (USA)`, `CASC (China)`, `Arianespace / ESA (Europe)`, and `Soviet / Russian military space forces` pass through unchanged.
- Mapped all 21 GCAT `country_code` values (`SU` -> `Soviet Union`, `GUF` -> `French Guiana`, `J` -> `Japan`, `TTPI` -> `Marshall Islands`, etc.); unknown codes keep the raw code.
- **Frontend updates**:
  - `frontend/js/pages/about.js`: Added a note in the Data Pipeline section stating that organisations come from GCAT groupings, and removed the Team/Member/Role/Batch table per user request.
  - `frontend/js/pages/compare.js` & `frontend/js/pages/predict.js`: Default view now shows the top 30 organisations by launch count, with an instant search box (`#org-q`) to filter/select from all 72 organisations (keeping any selected org outside the top 30 visible and defaulting Predict to `SpaceX (USA)`).
  - `frontend/js/pages/today.js`: Replaced CARTO dark basemap tiles (`basemaps.cartocdn.com`) with Esri World Dark Gray Base (`server.arcgisonline.com/.../World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}`) because CARTO tiles now render an `"API KEY REQUIRED carto.com/basemaps/apikey"` watermark without a paid CARTO key.
  - `frontend/js/pages/spacex.js`: Updated the Archive Notice banner to clarify that SpaceX launch records through 2026 come from our CSV dataset (`launches_clean.csv`) on Global Explorer, Compare, and Predict.
  - `backend/main.py`: Added `Cache-Control: no-store, max-age=0` on static `.html`/`.js`/`.css` files so browsers (e.g. Safari) immediately pick up frontend updates.
- **ISS position fallback (`backend/services/api_client.py`)**: `fetch_iss_position()` tries `api.wheretheiss.at` first (3.5s timeout) and falls back to `http://api.open-notify.org/iss-now.json` (which requires no API key) before falling back to disk snapshots.
- **NASA APOD fallback (`backend/services/api_client.py`)**: `fetch_nasa_apod()` tries `api.nasa.gov/planetary/apod` first (4s timeout); when NASA's APOD service returns `503 Service Unavailable` or times out, it falls back to NASA's live Image of the Day RSS feed (`https://www.nasa.gov/feeds/iotd-feed/`, no key required) and then `images-api.nasa.gov/search`, so Space Today displays a current NASA photograph and caption.
- **ISS crew source (`backend/services/api_client.py`)**: `api.open-notify.org/astros.json` stopped updating in 2024 (still listing Expedition 71 crew). Removed Open Notify from `fetch_iss_crew()`; primary source is `corquaid.github.io/international-space-station-APIs/JSON/people-in-space.json` (`iss: true`), and secondary fallback uses Launch Library 2 `v2.3.0` active ISS expeditions (`https://ll.thespacedevs.com/2.3.0/expeditions/?is_active=true&space_station=4&mode=detailed`), guarded by the shared 12/hour LL2 rate limit (with `launches/upcoming/` and `launches/previous/` also migrated to `v2.3.0`).

## 3. ML `year` Feature Decision (`backend/ml/train.py`, `backend/ml/features.py`)
`features.py` computes `org_success_rate` and `org_recent_rate_10` over `parent_org` so models see each agency's full grouped track record. We trained and tuned all 4 classifiers (`Logistic Regression`, `Random Forest`, `XGBoost`, `Soft-voting ensemble`) using 4-fold `TimeSeriesSplit` CV on the oldest 80% of launches and evaluated on the newest 20% holdout (`failed = 1`):
- **WITH `year`**: Best model = `Random Forest` (`Precision=0.364`, `Recall=0.561`, `F1=0.441`, `ROC-AUC=0.842`, `PR-AUC=0.352`)
- **WITHOUT `year`**: Best model = `Random Forest` (`Precision=0.378`, `Recall=0.544`, `F1=0.446`, `ROC-AUC=0.874`, `PR-AUC=0.354`)
- **Decision**: Kept **WITHOUT `year`** (`include_year=False`). Removing `year` improved failure-class PR-AUC (`0.354` vs `0.352`), F1 (`0.446` vs `0.441`), and ROC-AUC (`0.874` vs `0.842`), and avoids extrapolating a monotonic `year` trend beyond the training horizon. Grouping via `parent_org` also raised failure PR-AUC from `0.336` to `0.354`.
- **Threshold tuning**: Because failures are rare (~6.8% overall), `_tune_threshold_cv` selects the decision threshold via chronological CV alongside `class_weight="balanced"` / `scale_pos_weight`.

## 4. External APIs & Snapshots (`backend/services/`, `data/snapshots/`)
- Built modular `cache.py` (in-memory TTL), `rate_limit.py` (sliding-window hourly guard, including a shared 12/hour cap across Launch Library 2 upcoming & recent), `circuit_breaker.py` (trips for 10 minutes after 3 consecutive failures), and `api_client.py` (10s timeout, 2 retries, disk snapshot + bundled fallback).
- Added `/api/news` (Spaceflight News API v4) to complete all 29 endpoints alongside `/api/health` and the 27 analytics/ML/space endpoints.
- Running `scripts/refresh_snapshots.py` fetched live snapshots for **Launch Library 2 (upcoming & recent)**, **NASA NeoWs (asteroids)**, **ISS position**, **Open Notify crew**, and **Spaceflight News**.
- **NASA APOD** and **NASA DONKI** returned `HTTP 503` during snapshot refresh and **SpaceX API v4** timed out (`ReadTimeout`), so those 5 snapshot files (`nasa_apod.json`, `nasa_flares.json`, `spacex_overview.json`, `spacex_launches.json`, `spacex_landings.json`) store fallback snapshots from `frontend/data/sample/external.json` and can be refreshed later via `scripts/refresh_snapshots.py` or `.github/workflows/refresh-snapshots.yml`.
