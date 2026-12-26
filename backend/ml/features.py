"""Leak-free chronological feature engineering for orbital launch failure prediction."""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

import numpy as np
import pandas as pd

FEATURE_LABELS: dict[str, str] = {
    "org_recent_rate_10": "Organisation recent success rate (last 10)",
    "org_success_rate": "Organisation success rate",
    "rocket_success_rate": "Rocket success rate",
    "global_recent_rate_50": "Global success rate (last 50)",
    "site_success_rate": "Launch site success rate",
    "rocket_launches_so_far": "Rocket launches so far",
    "years_active": "Years active",
    "country_success_rate": "Country success rate",
    "year": "Year",
}

ALL_FEATURE_COLS: list[str] = list(FEATURE_LABELS.keys())
NO_YEAR_FEATURE_COLS: list[str] = [c for c in ALL_FEATURE_COLS if c != "year"]
FEATURE_COLS: list[str] = ALL_FEATURE_COLS
PRIOR_RATE = 0.90
PRIOR_WEIGHT = 5.0


def _smoothed_rate(successes: float, total: int, prior: float = PRIOR_RATE, k: float = PRIOR_WEIGHT) -> float:
    return float((successes + prior * k) / (total + k))


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a clean, chronologically ordered copy using parent_org (when present) as `org`."""
    from backend.data.lookups import resolve_country, resolve_org

    out = df.copy()
    out["date"] = out["date"].fillna("").astype(str).str.strip()
    out["year"] = pd.to_numeric(out["year"], errors="coerce").fillna(0).astype(int)
    if "org" not in out.columns:
        if "parent_org" in out.columns:
            raw_org = out["organisation"].fillna("Unknown").astype(str).str.strip() if "organisation" in out.columns else "Unknown"
            p_org = out["parent_org"].fillna("").astype(str).str.strip()
            p_org = p_org.where(p_org != "", raw_org)
            out["org"] = p_org.map(resolve_org)
        elif "organisation" in out.columns:
            out["org"] = out["organisation"].fillna("Unknown").astype(str).str.strip().map(resolve_org)
        else:
            out["org"] = "Unknown"
    out["org"] = out["org"].fillna("Unknown").astype(str).str.strip()
    out["rocket"] = out["rocket"].fillna("Unknown").astype(str).str.strip()
    if "site" not in out.columns and "site_name" in out.columns:
        out["site"] = out["site_name"]
    out["site"] = out["site"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    if "country" not in out.columns and "country_code" in out.columns:
        out["country"] = out["country_code"].map(resolve_country)
    out["country"] = out["country"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    out["failed"] = pd.to_numeric(out["failed"], errors="coerce").fillna(0).astype(int)
    return out.sort_values("date", kind="mergesort").reset_index(drop=True)


def build_training_features(df: pd.DataFrame, include_year: bool = True) -> tuple[pd.DataFrame, np.ndarray]:
    """Compute expanding/rolling historical features strictly prior to each launch row."""
    ordered = prepare_dataframe(df)

    org_succ: dict[str, int] = defaultdict(int)
    org_tot: dict[str, int] = defaultdict(int)
    org_recent: dict[str, deque[int]] = defaultdict(lambda: deque(maxlen=10))
    org_first_year: dict[str, int] = {}

    rocket_succ: dict[str, int] = defaultdict(int)
    rocket_tot: dict[str, int] = defaultdict(int)

    site_succ: dict[str, int] = defaultdict(int)
    site_tot: dict[str, int] = defaultdict(int)

    country_succ: dict[str, int] = defaultdict(int)
    country_tot: dict[str, int] = defaultdict(int)

    global_recent: deque[int] = deque(maxlen=50)

    records: list[dict[str, float]] = []
    for row in ordered.itertuples(index=False):
        org, rocket, site, country = row.org, row.rocket, row.site, row.country
        year = int(row.year)
        succ = 1 - int(row.failed)

        rec_o = org_recent[org]
        first_y = org_first_year.get(org, year)

        records.append(
            {
                "org_recent_rate_10": _smoothed_rate(sum(rec_o), len(rec_o)),
                "org_success_rate": _smoothed_rate(org_succ[org], org_tot[org]),
                "rocket_success_rate": _smoothed_rate(rocket_succ[rocket], rocket_tot[rocket]),
                "global_recent_rate_50": _smoothed_rate(sum(global_recent), len(global_recent)),
                "site_success_rate": _smoothed_rate(site_succ[site], site_tot[site]),
                "rocket_launches_so_far": float(rocket_tot[rocket]),
                "years_active": float(max(0, year - first_y)),
                "country_success_rate": _smoothed_rate(country_succ[country], country_tot[country]),
                "year": float(year),
            }
        )

        # Update running statistics strictly AFTER extracting features for row i
        org_succ[org] += succ
        org_tot[org] += 1
        org_recent[org].append(succ)
        if org not in org_first_year:
            org_first_year[org] = year

        rocket_succ[rocket] += succ
        rocket_tot[rocket] += 1

        site_succ[site] += succ
        site_tot[site] += 1

        country_succ[country] += succ
        country_tot[country] += 1

        global_recent.append(succ)

    cols = ALL_FEATURE_COLS if include_year else NO_YEAR_FEATURE_COLS
    X = pd.DataFrame(records, columns=cols)
    y = ordered["failed"].to_numpy(dtype=int)
    return X, y


def build_inference_state(df: pd.DataFrame) -> dict[str, Any]:
    """Summarize historical entity statistics needed for fast single-launch inference."""
    ordered = prepare_dataframe(df)
    global_rate = float(1.0 - ordered["failed"].mean()) if len(ordered) else PRIOR_RATE
    last_50 = ordered.tail(50)
    global_recent_50 = _smoothed_rate(float((1 - last_50["failed"]).sum()), len(last_50), PRIOR_RATE)

    def _agg(col: str) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for key, grp in ordered.groupby(col, sort=False):
            n = int(len(grp))
            s = int((1 - grp["failed"]).sum())
            tail10 = grp.tail(10)
            s10 = int((1 - tail10["failed"]).sum())
            out[str(key)] = {
                "launches": n,
                "successes": s,
                "raw_rate": s / n if n else 0.0,
                "smoothed_rate": _smoothed_rate(s, n, PRIOR_RATE),
                "recent_10_rate": _smoothed_rate(s10, len(tail10), PRIOR_RATE),
                "first_year": int(grp["year"].min()),
                "country": str(grp["country"].mode().iloc[0]) if "country" in grp else "Unknown",
            }
        return out

    return {
        "prior_rate": PRIOR_RATE,
        "global_rate": global_rate,
        "global_recent_rate_50": global_recent_50,
        "year_min": int(ordered["year"].min()) if len(ordered) else 1957,
        "year_max": int(ordered["year"].max()) if len(ordered) else 2026,
        "orgs": _agg("org"),
        "rockets": _agg("rocket"),
        "sites": _agg("site"),
        "countries": _agg("country"),
    }
