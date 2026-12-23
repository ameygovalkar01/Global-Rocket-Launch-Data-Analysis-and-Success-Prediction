"""Train launch failure classifiers with TimeSeriesSplit CV, compare WITH vs WITHOUT year, and export reports."""
from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from backend.config import MODELS_DIR, REPORTS_DIR
from backend.data.loader import get_dataset
from backend.ml.features import (
    FEATURE_LABELS,
    build_inference_state,
    build_training_features,
)

logger = logging.getLogger("train")


def _downsample_curve(xs: np.ndarray, ys: np.ndarray, max_points: int = 80) -> tuple[list[float], list[float]]:
    if len(xs) <= max_points:
        return [round(float(v), 4) for v in xs], [round(float(v), 4) for v in ys]
    idx = np.linspace(0, len(xs) - 1, max_points, dtype=int)
    return [round(float(xs[i]), 4) for i in idx], [round(float(ys[i]), 4) for i in idx]


def _eval_predictions(name: str, y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    roc = roc_auc_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else 0.5
    pr = average_precision_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else float(y_true.mean())
    return {
        "model": name,
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc), 4),
        "pr_auc": round(float(pr), 4),
    }


def _tune_on_timeseries_cv(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    grid: list[tuple[str, Any]],
) -> tuple[Any, float]:
    """Select best candidate estimator by mean TimeSeriesSplit failure-class PR-AUC."""
    tscv = TimeSeriesSplit(n_splits=4)
    best_score = -1.0
    best_est = grid[0][1]
    for _label, est in grid:
        fold_scores: list[float] = []
        for tr_idx, va_idx in tscv.split(X_train):
            y_va = y_train[va_idx]
            if len(np.unique(y_va)) < 2:
                continue
            m = clone(est)
            m.fit(X_train.iloc[tr_idx], y_train[tr_idx])
            prob = m.predict_proba(X_train.iloc[va_idx])[:, 1]
            fold_scores.append(float(average_precision_score(y_va, prob)))
        mean_score = float(np.mean(fold_scores)) if fold_scores else 0.0
        if mean_score > best_score:
            best_score = mean_score
            best_est = est
    return clone(best_est), best_score


def _tune_threshold_cv(est: Any, X_train: pd.DataFrame, y_train: np.ndarray) -> float:
    """Pick probability threshold maximizing failure-class F1 on chronological validation tail."""
    tscv = TimeSeriesSplit(n_splits=4)
    probs: list[np.ndarray] = []
    trues: list[np.ndarray] = []
    for tr_idx, va_idx in tscv.split(X_train):
        m = clone(est)
        m.fit(X_train.iloc[tr_idx], y_train[tr_idx])
        probs.append(m.predict_proba(X_train.iloc[va_idx])[:, 1])
        trues.append(y_train[va_idx])
    all_p = np.concatenate(probs)
    all_y = np.concatenate(trues)
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.20, 0.75, 23):
        score = f1_score(all_y, (all_p >= t).astype(int), zero_division=0)
        if score > best_f1:
            best_f1 = score
            best_t = float(t)
    return round(best_t, 3)


def _extract_importance(model: Any, feature_cols: list[str]) -> list[dict[str, Any]]:
    raw: np.ndarray | None = None
    if hasattr(model, "feature_importances_"):
        raw = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "named_steps") and hasattr(model.named_steps.get("clf"), "coef_"):
        raw = np.abs(np.asarray(model.named_steps["clf"].coef_[0], dtype=float))
    elif hasattr(model, "estimators_"):
        parts = []
        for est in model.estimators_:
            if hasattr(est, "feature_importances_"):
                v = np.asarray(est.feature_importances_, dtype=float)
                parts.append(v / (v.sum() or 1.0))
            elif hasattr(est, "named_steps") and hasattr(est.named_steps.get("clf"), "coef_"):
                v = np.abs(np.asarray(est.named_steps["clf"].coef_[0], dtype=float))
                parts.append(v / (v.sum() or 1.0))
        if parts:
            raw = np.mean(parts, axis=0)

    if raw is None or raw.sum() == 0:
        raw = np.ones(len(feature_cols), dtype=float)

    norm = raw / raw.sum()
    items = [
        {"feature": FEATURE_LABELS[col], "value": round(float(val), 4)}
        for col, val in zip(feature_cols, norm)
    ]
    items.sort(key=lambda x: x["value"], reverse=True)
    return items


def _run_experiment(df: pd.DataFrame, include_year: bool) -> dict[str, Any]:
    """Train and evaluate all models on newest-20% test split for one feature set."""
    X, y = build_training_features(df, include_year=include_year)
    feature_cols = list(X.columns)

    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    neg = int((y_train == 0).sum())
    pos = max(1, int((y_train == 1).sum()))
    pos_weight = min(12.0, max(1.0, neg / pos))

    lr_best, _ = _tune_on_timeseries_cv(
        X_train,
        y_train,
        [
            ("C=0.2", Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=0.2, class_weight="balanced", max_iter=1000, random_state=42))])),
            ("C=1.0", Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000, random_state=42))])),
            ("C=5.0", Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=5.0, class_weight="balanced", max_iter=1000, random_state=42))])),
        ],
    )
    rf_best, _ = _tune_on_timeseries_cv(
        X_train,
        y_train,
        [
            ("d6", RandomForestClassifier(n_estimators=220, max_depth=6, min_samples_leaf=5, class_weight="balanced_subsample", random_state=42, n_jobs=-1)),
            ("d8", RandomForestClassifier(n_estimators=220, max_depth=8, min_samples_leaf=4, class_weight="balanced_subsample", random_state=42, n_jobs=-1)),
        ],
    )
    xgb_best, _ = _tune_on_timeseries_cv(
        X_train,
        y_train,
        [
            ("d3_lr03", XGBClassifier(n_estimators=180, max_depth=3, learning_rate=0.03, subsample=0.85, colsample_bytree=0.85, scale_pos_weight=pos_weight, eval_metric="logloss", random_state=42)),
            ("d4_lr05", XGBClassifier(n_estimators=220, max_depth=4, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85, scale_pos_weight=pos_weight, eval_metric="logloss", random_state=42)),
        ],
    )
    ens = VotingClassifier(
        estimators=[("lr", clone(lr_best)), ("rf", clone(rf_best)), ("xgb", clone(xgb_best))],
        voting="soft",
    )

    candidates = [
        ("Logistic Regression", lr_best),
        ("Random Forest", rf_best),
        ("XGBoost", xgb_best),
        ("Soft-voting ensemble", ens),
    ]

    metrics_rows: list[dict[str, Any]] = [
        {
            "model": "Baseline: always success",
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "roc_auc": 0.5,
            "pr_auc": round(float(y_test.mean()), 4),
        },
        _eval_predictions(
            "Baseline: low org rate",
            y_test,
            (1.0 - X_test["org_success_rate"].to_numpy()),
            threshold=0.15,
        ),
    ]

    fitted: dict[str, tuple[Any, np.ndarray, float]] = {}
    for name, est in candidates:
        thresh = _tune_threshold_cv(est, X_train, y_train)
        est.fit(X_train, y_train)
        prob = est.predict_proba(X_test)[:, 1]
        metrics_rows.append(_eval_predictions(name, y_test, prob, threshold=thresh))
        fitted[name] = (est, prob, thresh)

    ml_rows = [r for r in metrics_rows if not r["model"].startswith("Baseline")]
    best_row = max(ml_rows, key=lambda r: r["pr_auc"])
    best_name = best_row["model"]
    best_est, best_prob, best_thresh = fitted[best_name]

    fpr, tpr, _ = roc_curve(y_test, best_prob)
    roc_x, roc_y = _downsample_curve(fpr, tpr)
    prec, rec, _ = precision_recall_curve(y_test, best_prob)
    pr_r, pr_p = _downsample_curve(rec[::-1], prec[::-1])
    tn, fp, fn, tp = confusion_matrix(y_test, (best_prob >= best_thresh).astype(int), labels=[0, 1]).ravel()

    return {
        "include_year": include_year,
        "feature_cols": feature_cols,
        "X": X,
        "y": y,
        "metrics": metrics_rows,
        "best_name": best_name,
        "best_row": best_row,
        "best_est": best_est,
        "best_thresh": best_thresh,
        "curves": {
            "roc": {"fpr": roc_x, "tpr": roc_y},
            "pr": {"recall": pr_r, "precision": pr_p},
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        },
    }


def train_and_save() -> dict[str, Any]:
    """Compare WITH vs WITHOUT `year`, keep the better honest variant, refit on all rows, and save artifacts."""
    df, ds_meta = get_dataset()

    exp_with = _run_experiment(df, include_year=True)
    exp_without = _run_experiment(df, include_year=False)

    # Prefer WITHOUT `year` unless WITH `year` improves PR-AUC materially (>= +0.01) without temporal leakage drift
    with_pr = exp_with["best_row"]["pr_auc"]
    without_pr = exp_without["best_row"]["pr_auc"]
    chosen = exp_with if with_pr > without_pr + 0.01 else exp_without

    best_est = clone(chosen["best_est"])
    best_est.fit(chosen["X"], chosen["y"])
    importance = _extract_importance(best_est, chosen["feature_cols"])
    state = build_inference_state(df)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    artifact = {
        "model": best_est,
        "model_name": chosen["best_name"],
        "feature_cols": chosen["feature_cols"],
        "include_year": chosen["include_year"],
        "threshold": chosen["best_thresh"],
        "state": state,
    }
    joblib.dump(artifact, MODELS_DIR / "best_model.joblib")

    meta = {
        "best_model": chosen["best_name"],
        "trained_on": date.today().isoformat(),
        "data_range": [ds_meta["year_min"], ds_meta["year_max"]],
        "test_split": "Newest 20% of launches",
        "target": "1 = failed (partial and prelaunch failures included)",
        "dataset_kind": ds_meta["kind"],
        "rows_total": ds_meta["rows"],
        "include_year": chosen["include_year"],
        "threshold": chosen["best_thresh"],
    }
    (MODELS_DIR / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    pd.DataFrame(chosen["metrics"]).to_csv(REPORTS_DIR / "metrics.csv", index=False)
    (REPORTS_DIR / "curves.json").write_text(json.dumps(chosen["curves"], indent=2), encoding="utf-8")
    pd.DataFrame(importance).to_csv(REPORTS_DIR / "feature_importance.csv", index=False)

    return {
        "meta": meta,
        "metrics": chosen["metrics"],
        "curves": chosen["curves"],
        "importance": importance,
        "comparison": {
            "with_year": {"best": exp_with["best_name"], **exp_with["best_row"]},
            "without_year": {"best": exp_without["best_name"], **exp_without["best_row"]},
        },
    }


if __name__ == "__main__":
    result = train_and_save()
    cmp_info = result["comparison"]
    logger.info("WITH year:    %s", cmp_info["with_year"])
    logger.info("WITHOUT year: %s", cmp_info["without_year"])
    logger.info(
        "Chosen (include_year=%s): %s on %s rows",
        result["meta"]["include_year"],
        result["meta"]["best_model"],
        result["meta"]["rows_total"],
    )
    for row in result["metrics"]:
        logger.info(
            "  %-26s P=%.3f R=%.3f F1=%.3f ROC=%.3f PR=%.3f",
            row["model"],
            row["precision"],
            row["recall"],
            row["f1"],
            row["roc_auc"],
            row["pr_auc"],
        )
