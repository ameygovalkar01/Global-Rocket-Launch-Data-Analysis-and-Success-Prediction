"""Model evaluation metadata, metrics, curves, and feature importance endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.ml.predictor import (
    get_model_curves,
    get_model_importance,
    get_model_meta,
    get_model_metrics,
)
from backend.services.api_client import make_meta

router = APIRouter(tags=["model"])


@router.get("/model/meta")
def model_meta() -> dict[str, Any]:
    return {"data": get_model_meta(), "meta": make_meta("snapshot", note="Trained model metadata")}


@router.get("/model/metrics")
def model_metrics() -> dict[str, Any]:
    return {"data": get_model_metrics(), "meta": make_meta("snapshot", note="Chronological test split metrics")}


@router.get("/model/curves")
def model_curves() -> dict[str, Any]:
    return {"data": get_model_curves(), "meta": make_meta("snapshot", note="ROC, PR & confusion matrix")}


@router.get("/model/importance")
def model_importance() -> dict[str, Any]:
    return {"data": get_model_importance(), "meta": make_meta("snapshot", note="Model feature importance")}
