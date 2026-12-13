"""ML launch success prediction and sensitivity endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.data.loader import get_dataset
from backend.ml.predictor import predict_launch, predict_whatif
from backend.schemas import (
    PredictOptionsResponse,
    PredictResponse,
    PredictWhatIfResponse,
)
from backend.services.api_client import make_meta

router = APIRouter(tags=["predict"])


class PredictRequest(BaseModel):
    org: str = Field(..., min_length=1)
    rocket: str = Field(..., min_length=1)
    site: str = Field(..., min_length=1)
    year: int = Field(..., ge=1957, le=2040)


@router.get("/predict/options", response_model=PredictOptionsResponse)
def predict_options() -> PredictOptionsResponse:
    df, meta = get_dataset()
    orgs = df["org"].value_counts().index.tolist()
    rockets = {o: df[df["org"] == o]["rocket"].value_counts().index.tolist() for o in orgs}
    sites = {o: df[df["org"] == o]["site"].value_counts().index.tolist() for o in orgs}
    return PredictOptionsResponse(
        data={"orgs": orgs, "rockets": rockets, "sites": sites},
        meta=make_meta("live" if meta["kind"].startswith("kaggle") else "snapshot", note="ML feature catalog"),
    )


@router.post("/predict", response_model=PredictResponse)
def run_predict(body: PredictRequest) -> PredictResponse:
    result = predict_launch(body.org, body.rocket, body.site, body.year)
    return PredictResponse(data=result, meta=make_meta("live", note="ML model inference"))


@router.post("/predict/whatif", response_model=PredictWhatIfResponse)
def run_whatif(body: PredictRequest) -> PredictWhatIfResponse:
    result = predict_whatif(body.org, body.rocket, body.site, body.year)
    return PredictWhatIfResponse(data=result, meta=make_meta("live", note="ML sensitivity analysis"))
