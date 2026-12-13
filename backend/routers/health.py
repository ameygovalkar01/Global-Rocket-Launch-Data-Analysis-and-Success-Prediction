"""Backend and external API health status endpoint."""
from __future__ import annotations

from fastapi import APIRouter

from backend.ml.predictor import get_model_status
from backend.schemas import HealthResponse
from backend.services.api_client import make_meta, source_statuses

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        data={
            "model": get_model_status(),
            "sources": source_statuses(),
        },
        meta=make_meta("live", note="FastAPI backend online"),
    )
