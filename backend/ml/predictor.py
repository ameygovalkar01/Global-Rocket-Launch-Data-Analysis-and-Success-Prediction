"""Model loading, launch success prediction, factor attribution, and what-if analysis."""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import joblib
import pandas as pd

from backend.config import MODELS_DIR, REPORTS_DIR
from backend.data.loader import get_dataset
from backend.ml.features import PRIOR_RATE


def ensure_trained() -> None:
    """Ensure model artifacts and evaluation reports exist on disk."""
    required = [
        MODELS_DIR / "best_model.joblib",
        MODELS_DIR / "meta.json",
        REPORTS_DIR / "metrics.csv",
        REPORTS_DIR / "curves.json",
        REPORTS_DIR / "feature_importance.csv",
    ]
    if not all(p.exists() for p in required):
        from backend.ml.train import train_and_save
        train_and_save()


@lru_cache(maxsize=1)
def _load_artifact() -> dict[str, Any]:
    ensure_trained()
    return joblib.load(MODELS_DIR / "best_model.joblib")


def reload_model() -> None:
    """Clear cached model artifact so newly trained files are picked up."""
    _load_artifact.cache_clear()


def _verdict(p_success: float) -> str:
    if p_success >= 0.93:
        return "Likely success"
    if p_success >= 0.85:
        return "Probable success"
    return "Elevated risk"


def _confidence(org_n: int, rocket_n: int) -> str:
    n = min(org_n, rocket_n or org_n)
    if n >= 30:
        return "High"
    if n >= 10:
        return "Medium"
    return "Low"


def _build_feature_row(
    state: dict[str, Any],
    org: str,
    rocket: str,
    site: str,
    year: int,
) -> tuple[dict[str, float], dict[str, dict[str, Any]]]:
    prior = float(state.get("prior_rate", PRIOR_RATE))
    org_rec = state["orgs"].get(org)
    roc_rec = state["rockets"].get(rocket)
    sit_rec = state["sites"].get(site)

    country = (sit_rec or org_rec or {}).get("country", "Unknown")
    ctry_rec = state["countries"].get(country)

    first_year = org_rec["first_year"] if org_rec else year
    row = {
        "org_recent_rate_10": org_rec["recent_10_rate"] if org_rec else prior,
        "org_success_rate": org_rec["smoothed_rate"] if org_rec else prior,
        "rocket_success_rate": roc_rec["smoothed_rate"] if roc_rec else prior,
        "global_recent_rate_50": state["global_recent_rate_50"],
        "site_success_rate": sit_rec["smoothed_rate"] if sit_rec else prior,
        "rocket_launches_so_far": float(roc_rec["launches"] if roc_rec else 0),
        "years_active": float(max(0, year - first_year)),
        "country_success_rate": ctry_rec["smoothed_rate"] if ctry_rec else prior,
        "year": float(year),
    }

    records = {
        "org": {
            "name": org,
            "launches": org_rec["launches"] if org_rec else 0,
            "rate": org_rec["raw_rate"] if org_rec else 0.0,
        },
        "rocket": {
            "name": rocket,
            "launches": roc_rec["launches"] if roc_rec else 0,
            "rate": roc_rec["raw_rate"] if roc_rec else 0.0,
        },
        "site": {
            "name": site,
            "launches": sit_rec["launches"] if sit_rec else 0,
            "rate": sit_rec["raw_rate"] if sit_rec else 0.0,
        },
    }
    return row, records


def _predict_row(model: Any, row: dict[str, float], feature_cols: list[str]) -> float:
    frame = pd.DataFrame([{c: row[c] for c in feature_cols}], columns=feature_cols)
    p_fail = float(model.predict_proba(frame)[0, 1])
    return float(max(0.01, min(0.995, 1.0 - p_fail)))


def predict_launch(org: str, rocket: str, site: str, year: int) -> dict[str, Any]:
    """Predict failure/success probability, verdict, confidence, records, and factor contributions."""
    art = _load_artifact()
    model = art["model"]
    state = art["state"]
    feature_cols: list[str] = art["feature_cols"]
    row, records = _build_feature_row(state, org, rocket, site, year)
    p_success = _predict_row(model, row, feature_cols)
    p_fail = 1.0 - p_success

    g = float(state.get("global_rate", PRIOR_RATE))
    baseline = {
        "org_recent_rate_10": g,
        "org_success_rate": g,
        "rocket_success_rate": g,
        "global_recent_rate_50": g,
        "site_success_rate": g,
        "rocket_launches_so_far": 15.0,
        "years_active": 10.0,
        "country_success_rate": g,
        "year": float(state["year_max"]),
    }

    groups = [
        ("Organisation", ["org_recent_rate_10", "org_success_rate", "years_active", "country_success_rate"]),
        ("Rocket", ["rocket_success_rate", "rocket_launches_so_far"]),
        ("Launch site", ["site_success_rate"]),
        ("Era (technology level)", ["global_recent_rate_50", "year"]),
    ]
    factors = []
    for label, cols in groups:
        counterfactual = dict(row)
        for col in cols:
            if col in feature_cols:
                counterfactual[col] = baseline[col]
        p_without = _predict_row(model, counterfactual, feature_cols)
        factors.append({"name": label, "impact": round((p_success - p_without) * 100.0, 2)})

    return {
        "p_fail": round(p_fail, 4),
        "p_success": round(p_success, 4),
        "verdict": _verdict(p_success),
        "confidence": _confidence(records["org"]["launches"], records["rocket"]["launches"]),
        "records": records,
        "factors": factors,
    }


def predict_whatif(org: str, rocket: str, site: str, year: int) -> dict[str, Any]:
    """Compare baseline prediction against top alternative orgs, rockets, and sites."""
    df, _ = get_dataset()
    base = predict_launch(org, rocket, site, year)["p_success"]

    top_orgs = df["org"].value_counts().index.tolist()
    org_df = df[df["org"] == org]
    top_rockets = org_df["rocket"].value_counts().index.tolist()
    top_sites = org_df["site"].value_counts().index.tolist()

    scenarios: list[tuple[str, str, str, str]] = []
    for alt_o in [o for o in top_orgs if o != org][:3]:
        scenarios.append((f"Organisation \u2192 {alt_o}", alt_o, rocket, site))
    for alt_r in [r for r in top_rockets if r != rocket][:2]:
        scenarios.append((f"Rocket \u2192 {alt_r}", org, alt_r, site))
    for alt_s in [s for s in top_sites if s != site][:2]:
        scenarios.append((f"Launch site \u2192 {alt_s}", org, rocket, alt_s))

    rows = [
        {
            "change": label,
            "p_success": predict_launch(o, r, s, year)["p_success"],
        }
        for label, o, r, s in scenarios
    ]
    return {"base": base, "rows": rows}


def get_model_meta() -> dict[str, Any]:
    ensure_trained()
    return json.loads((MODELS_DIR / "meta.json").read_text(encoding="utf-8"))


def get_model_metrics() -> list[dict[str, Any]]:
    ensure_trained()
    return pd.read_csv(REPORTS_DIR / "metrics.csv").to_dict(orient="records")


def get_model_curves() -> dict[str, Any]:
    ensure_trained()
    return json.loads((REPORTS_DIR / "curves.json").read_text(encoding="utf-8"))


def get_model_importance() -> list[dict[str, Any]]:
    ensure_trained()
    return pd.read_csv(REPORTS_DIR / "feature_importance.csv").to_dict(orient="records")


def get_model_status() -> str:
    try:
        _load_artifact()
        return "ok"
    except Exception:
        return "error"
