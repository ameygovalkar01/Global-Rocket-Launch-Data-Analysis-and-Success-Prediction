"""Tests for GCAT data loading with parent_org, lookups, leak-free features, training, and prediction."""
from __future__ import annotations

from backend.config import MODELS_DIR, ORG_GROUPS_PATH, REPORTS_DIR
from backend.data.loader import get_dataset
from backend.data.lookups import resolve_country, resolve_org
from backend.ml.features import ALL_FEATURE_COLS, build_inference_state, build_training_features
from backend.ml.predictor import _build_feature_row, predict_launch, predict_whatif
from backend.ml.train import train_and_save


def test_dataset_loader_parent_org_and_lookups():
    assert ORG_GROUPS_PATH.exists()
    df, meta = get_dataset()
    assert len(df) >= 7486
    assert df["org"].nunique() == 72
    assert meta["year_min"] == 1957
    assert meta["year_max"] == 2026
    assert not df["site"].isna().any()
    assert not df["country"].isna().any()

    # Grouped parent_org values and raw parent_org codes resolved via lookups
    assert int((df["org"] == "SpaceX (USA)").sum()) >= 746
    assert int((df["org"] == "Soviet / Russian military space forces").sum()) == 2892
    assert int((df["org"] == "Boeing Launch Services").sum()) == 76

    assert resolve_org("SPX") == "SpaceX"
    assert resolve_org("AE") == "Arianespace"
    assert resolve_org("UNKNOWN_CODE") == "UNKNOWN_CODE"
    assert resolve_country("SU") == "Soviet Union"
    assert resolve_country("GUF") == "French Guiana"
    assert resolve_country("J") == "Japan"
    assert resolve_country("XYZ") == "XYZ"


def test_features_no_nans_and_zero_leakage():
    df, _ = get_dataset()
    X1, y1 = build_training_features(df, include_year=True)
    assert list(X1.columns) == ALL_FEATURE_COLS
    assert len(X1) == len(df) == len(y1)
    assert not X1.isna().any().any()

    # Changing one launch's label MUST NOT change its own features (only strictly future rows)
    df_flipped = df.reset_index(drop=True).copy()
    idx = 2000
    df_flipped.loc[idx, "failed"] = 1 - int(df_flipped.loc[idx, "failed"])
    X2, _ = build_training_features(df_flipped, include_year=True)
    assert X1.iloc[idx].equals(X2.iloc[idx])
    assert X1.iloc[: idx + 1].equals(X2.iloc[: idx + 1])


def test_inference_state_and_prediction_with_unseen_fallback():
    df, _ = get_dataset()
    state = build_inference_state(df)
    assert state["prior_rate"] == 0.90
    assert "SpaceX (USA)" in state["orgs"]
    assert state["orgs"]["SpaceX (USA)"]["launches"] >= 746

    assert (MODELS_DIR / "best_model.joblib").exists()
    assert (MODELS_DIR / "meta.json").exists()
    assert (REPORTS_DIR / "metrics.csv").exists()
    assert (REPORTS_DIR / "curves.json").exists()
    assert (REPORTS_DIR / "feature_importance.csv").exists()

    known = predict_launch("SpaceX (USA)", "Falcon 9", "Cape Canaveral", 2026)
    assert 0.0 < known["p_success"] < 1.0
    assert abs(known["p_fail"] + known["p_success"] - 1.0) < 1e-3
    assert known["verdict"] in {"Likely success", "Probable success", "Elevated risk"}
    assert known["confidence"] in {"High", "Medium", "Low"}
    assert set(known["records"].keys()) == {"org", "rocket", "site"}
    assert len(known["factors"]) == 4

    unseen = predict_launch("BrandNewAgency", "UnknownRocket", "UnknownPad", 2027)
    assert 0.0 < unseen["p_success"] < 1.0
    assert unseen["confidence"] == "Low"
    assert unseen["records"]["org"]["launches"] == 0

    whatif = predict_whatif("SpaceX (USA)", "Falcon 9", "Cape Canaveral", 2026)
    assert 0.0 < whatif["base"] < 1.0
    assert len(whatif["rows"]) > 0


def test_train_entrypoint_produces_expected_reports():
    res = train_and_save()
    assert res["meta"]["best_model"]
    assert len(res["metrics"]) == 6
    assert "with_year" in res["comparison"] and "without_year" in res["comparison"]


def test_feature_row_prefers_site_country_over_org_country():
    state = {
        "prior_rate": 0.90,
        "global_recent_rate_50": 0.95,
        "orgs": {"Rocket Lab (USA/NZ)": {"recent_10_rate": 0.92, "smoothed_rate": 0.91, "first_year": 2017, "launches": 93, "raw_rate": 0.93, "country": "New Zealand"}},
        "rockets": {"Electron": {"smoothed_rate": 0.92, "launches": 90, "raw_rate": 0.93}},
        "sites": {"Wallops": {"smoothed_rate": 0.96, "launches": 20, "raw_rate": 0.95, "country": "United States"}},
        "countries": {
            "New Zealand": {"smoothed_rate": 0.88},
            "United States": {"smoothed_rate": 0.94},
        },
    }
    row, _ = _build_feature_row(state, "Rocket Lab (USA/NZ)", "Electron", "Wallops", 2026)
    assert row["country_success_rate"] == 0.94
