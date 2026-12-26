"""ML launch success prediction and sensitivity endpoints."""
from __future__ import annotations

from typing import Any

import difflib
from backend.ml.predictor import _load_artifact

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.data.loader import get_dataset
from backend.ml.predictor import predict_launch, predict_whatif
from backend.schemas import (
    PredictOptionsResponse,
    PredictResponse,
    PredictWhatIfResponse,
    UpcomingPredictRow,
    UpcomingPredictResponse,
)
from backend.services.api_client import fetch_upcoming_launches, make_meta
from backend.data.aliases import map_provider, map_rocket, map_pad, normalize_name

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


_ORG_CODE_TO_MODEL_NAME = {
    "SPX": "SpaceX (USA)",
    "EXPACE": "ExPace (CASIC)",
    "ZKYT": "CAS Space (Zhongke)",
    "CZHJ": "China Rocket (Chinarocket)",
    "GKLS": "Soviet / Russian military space forces",
    "MHI": "JAXA (Japan, incl. NASDA, ISAS, MHI)",
    "AVIO": "Arianespace / ESA (Europe)",
    "CASC": "CASC (China)",
}

def _auto_match(candidate: str, choices: list[str]) -> str | None:
    """Zero-dependency fallback matcher: exact (normalized) → substring → difflib close match.

    Returns the best match from *choices* or ``None`` if nothing connects.
    """
    norm_cand = normalize_name(candidate)

    # 1) Exact normalized match
    for ch in choices:
        if normalize_name(ch) == norm_cand:
            return ch

    # 2) Substring match (candidate contains choice or choice contains candidate)
    for ch in choices:
        norm_ch = normalize_name(ch)
        if norm_cand in norm_ch or norm_ch in norm_cand:
            return ch

    # 3) difflib get_close_matches (standard library, no deps)
    matches = difflib.get_close_matches(candidate, choices, n=1, cutoff=0.6)
    if matches:
        return matches[0]

    return None


@router.get("/predict/upcoming", response_model=UpcomingPredictResponse)
async def predict_upcoming() -> UpcomingPredictResponse:
    """Return upcoming LL2 launches with GCAT-mapped fields and ML success probabilities."""
    # Load artifact state once — flat dicts keyed by model name
    state = _load_artifact()["state"]

    ll2_resp = await fetch_upcoming_launches()
    raw_items = ll2_resp.get("data") or []
    results: list[UpcomingPredictRow] = []

    all_orgs: list[str] = list(state["orgs"].keys())
    all_rockets: list[str] = list(state["rockets"].keys())
    all_sites: list[str] = list(state["sites"].keys())

    for item in raw_items:
        provider = item.get("provider") or "Unknown"
        rocket = item.get("rocket") or "Unknown"
        pad = item.get("pad") or "Unknown"

        # ---------- Provider (org_code) resolution ----------
        org_code = map_provider(provider)
        if org_code is None:
            # Try _auto_match against known orgs
            matched = _auto_match(provider, all_orgs)
            if matched is not None:
                org_code = matched
            else:
                # Static + auto-match both failed
                results.append(
                    UpcomingPredictRow(
                        name=item.get("name") or provider,
                        provider=provider,
                        rocket=rocket,
                        pad=pad,
                        orbit=item.get("orbit", ""),
                        status=item.get("status", ""),
                        net=item.get("net", ""),
                        p_success=None,
                        verdict="insufficient_history",
                        confidence=None,
                    )
                )
                continue
        # Resolve org name for ML via the static code->name map
        org_name = _ORG_CODE_TO_MODEL_NAME.get(org_code, org_code)

        # ---------- Rocket resolution ----------
        rocket_mapped = map_rocket(rocket)
        if rocket_mapped is None:
            # Try _auto_match against rockets for this org
            org_prefix = org_code  # use org code as prefix for matching
            matched = _auto_match(rocket, all_rockets)
            if matched is not None:
                rocket_mapped = matched
            else:
                results.append(
                    UpcomingPredictRow(
                        name=item.get("name") or provider,
                        provider=provider,
                        rocket=rocket,
                        pad=pad,
                        orbit=item.get("orbit", ""),
                        status=item.get("status", ""),
                        net=item.get("net", ""),
                        p_success=None,
                        verdict="insufficient_history",
                        confidence=None,
                    )
                )
                continue

        # ---------- Pad resolution ----------
        pad_mapped = map_pad(pad)
        if pad_mapped is None:
            # Try _auto_match against pads for this org
            matched = _auto_match(pad, all_sites)
            if matched is not None:
                # Find the full tuple by looking up the normalized name
                # For now, try a simple substring re-match
                for alias, val in ((k, v) for k, v in globals().get("PAD_ALIASES", {}).items() if normalize_name(k) == normalize_name(matched) or normalize_name(matched) in normalize_name(k)) or []:
                    pad_mapped = val
                    break
                if pad_mapped is None:
                    # Last resort: just use the matched name as site_code
                    # This may not be a full tuple, so fall through to insufficient_history
                    pad_mapped = None
            if pad_mapped is None:
                results.append(
                    UpcomingPredictRow(
                        name=item.get("name") or provider,
                        provider=provider,
                        rocket=rocket_mapped,
                        pad=pad,
                        orbit=item.get("orbit", ""),
                        status=item.get("status", ""),
                        net=item.get("net", ""),
                        p_success=None,
                        verdict="insufficient_history",
                        confidence=None,
                    )
                )
                continue

        # Determine year from net date for prediction
        year = 2026  # default upcoming year; could parse from net
        try:
            from datetime import datetime
            dt = datetime.strptime(item.get("net", "2026-01-01"), "%Y-%m-%d")
            year = dt.year
        except Exception:
            year = 2026

        # Run ML prediction with mapped values
        # NOTE: pad_mapped[1] is the site_name used by the ML model (per plan #1)
        try:
            pred = predict_launch(org_name, rocket_mapped, pad_mapped[1], year)
            p_success = pred["p_success"]
            verdict = pred["verdict"]
            confidence = pred["confidence"]
        except Exception:
            p_success = None
            verdict = "insufficient_history"
            confidence = None

        # Cache the result by including meta
        results.append(
            UpcomingPredictRow(
                name=item.get("name") or provider,
                provider=provider,
                rocket=rocket_mapped,
                pad=f"{pad_mapped[0]} {pad_mapped[1]} {pad_mapped[2]}",
                orbit=item.get("orbit", ""),
                status=item.get("status", ""),
                net=item.get("net", ""),
                p_success=p_success,
                verdict=verdict,
                confidence=confidence,
            )
        )

    return UpcomingPredictResponse(data=results, meta=make_meta("cache", note="LL2 upcoming launches with ML predictions"))
