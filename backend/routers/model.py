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
from backend.schemas import (
    ModelCurvesResponse,
    ModelImportanceResponse,
    ModelMetaResponse,
    ModelMetricsResponse,
)
from backend.services.api_client import make_meta

router = APIRouter(tags=["model"])


@router.get("/model/meta", response_model=ModelMetaResponse)
def model_meta() -> ModelMetaResponse:
    return ModelMetaResponse(
        data=get_model_meta(),
        meta=make_meta("snapshot", note="Trained model metadata"),
    )


@router.get("/model/metrics", response_model=ModelMetricsResponse)
def model_metrics() -> ModelMetricsResponse:
    return ModelMetricsResponse(
        data=get_model_metrics(),
        meta=make_meta("snapshot", note="Chronological test split metrics"),
    )


@router.get("/model/curves", response_model=ModelCurvesResponse)
def model_curves() -> ModelCurvesResponse:
    return ModelCurvesResponse(
        data=get_model_curves(),
        meta=make_meta("snapshot", note="ROC, PR & confusion matrix"),
    )


@router.get("/model/importance", response_model=ModelImportanceResponse)
def model_importance() -> ModelImportanceResponse:
    return ModelImportanceResponse(
        data=get_model_importance(),
        meta=make_meta("snapshot", note="Model feature importance"),
    )
