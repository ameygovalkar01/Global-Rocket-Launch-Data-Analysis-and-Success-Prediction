"""Pydantic response models for all API endpoints."""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


# =============================================================================
# Common / Shared Models
# =============================================================================

class Meta(BaseModel):
    """Response metadata present in every API response."""
    source: str = Field(..., description="Data source: 'live', 'cache', 'snapshot', or 'error'")
    fetched_at: str = Field(..., description="ISO 8601 timestamp when data was fetched")
    age_seconds: int = Field(..., ge=0, description="Age of data in seconds")
    note: str = Field(default="", description="Human-readable note about the response")
    request_id: str | None = Field(default=None, description="Request id (echoed from X-Request-ID or generated)")


class ApiResponse(BaseModel):
    """Generic wrapper for all successful API responses."""
    data: Any = Field(..., description="Endpoint-specific payload")
    meta: Meta = Field(..., description="Response metadata")


class ErrorResponse(BaseModel):
    """Standard error response format."""
    data: None = None
    meta: Meta


# =============================================================================
# Health Endpoint (/api/health)
# =============================================================================

class ModelStatus(BaseModel):
    """ML model health indicator."""
    model: str = Field(..., description="Model status: 'ok' or 'error'")


class SourceStatus(BaseModel):
    """External API source status."""
    name: str
    status: str = Field(..., description="Status: 'ok', 'idle', 'degraded'")
    mode: str = Field(..., description="Mode: 'live', 'cache', 'snapshot'")
    updated: str = Field(..., description="ISO 8601 timestamp of last update")
    limit: str = Field(..., description="Rate limit description")


class HealthData(BaseModel):
    """Health check payload."""
    model: str
    sources: list[SourceStatus]


class HealthResponse(ApiResponse):
    data: HealthData


# =============================================================================
# Stats / Summary Endpoint (/api/stats/summary)
# =============================================================================

class StatsSummaryData(BaseModel):
    """Summary statistics for the launch dataset."""
    launches: int = Field(..., ge=0, description="Total number of launches")
    organisations: int = Field(..., ge=0, description="Number of unique organisations")
    countries: int = Field(..., ge=0, description="Number of unique countries")
    success_rate: float = Field(..., ge=0.0, le=1.0, description="Global success rate (0-1)")
    year_min: int = Field(..., description="Earliest year in dataset")
    year_max: int = Field(..., description="Latest year in dataset")


class StatsSummaryResponse(ApiResponse):
    data: StatsSummaryData


# =============================================================================
# History / Launches Endpoint (/api/history/launches)
# =============================================================================

class LaunchRow(BaseModel):
    """Single launch record in history."""
    date: str
    org: str
    rocket: str
    site: str
    country: str
    outcome: str = Field(..., description="'Success' or 'Failure'")
    flight_profile: str = Field(default="orbital", description="'orbital' or 'suborbital'")


class HistoryLaunchesData(BaseModel):
    """Paginated launch history."""
    total: int = Field(..., ge=0)
    page: int = Field(..., ge=1)
    size: int = Field(..., ge=1)
    rows: list[LaunchRow]


class HistoryLaunchesResponse(ApiResponse):
    data: HistoryLaunchesData


# =============================================================================
# Charts Endpoints
# =============================================================================

class LaunchesPerYearData(BaseModel):
    """Yearly launch counts split by outcome."""
    years: list[int]
    success: list[int]
    failure: list[int]


class LaunchesPerYearResponse(ApiResponse):
    data: LaunchesPerYearData


class SuccessTrendData(BaseModel):
    """Rolling success rate trend over years."""
    years: list[int]
    rate: list[float]


class SuccessTrendResponse(ApiResponse):
    data: SuccessTrendData


class RocketStat(BaseModel):
    """Top rocket statistics."""
    name: str
    launches: int
    rate: float


class RocketsResponse(ApiResponse):
    data: list[RocketStat]


class CountryStat(BaseModel):
    """Country launch statistics."""
    country: str
    launches: int
    rate: float


class CountriesResponse(ApiResponse):
    data: list[CountryStat]


# =============================================================================
# Organisations Endpoints
# =============================================================================

class OrganisationSummary(BaseModel):
    """Organisation-level summary."""
    name: str
    country: str
    launches: int
    rate: float
    first: int
    last: int
    top_rocket: Optional[str] = None


class OrganisationsResponse(ApiResponse):
    data: list[OrganisationSummary]


class OrganisationDetailData(BaseModel):
    """Detailed organisation info (can be None if not found)."""
    name: str
    country: str
    launches: int
    rate: float
    first: int
    last: int
    top_rocket: Optional[str] = None


class OrganisationDetailResponse(ApiResponse):
    data: Optional[OrganisationDetailData] = None


# =============================================================================
# Compare Endpoint (/api/compare)
# =============================================================================

class CompareSeries(BaseModel):
    """Time series for one organisation."""
    years: list[int]
    launches: list[int]
    rate: list[Optional[float]]


class CompareOrg(BaseModel):
    """Organisation comparison entry."""
    name: str
    country: str
    launches: int
    rate: float
    first: int
    last: int
    top_rocket: Optional[str] = None
    years_active: int
    series: CompareSeries


class CompareResponse(ApiResponse):
    data: list[CompareOrg]


# =============================================================================
# Prediction Endpoints (/api/predict/options, /api/predict, /api/predict/whatif)
# =============================================================================

class PredictOptionsData(BaseModel):
    """Available options for prediction form."""
    orgs: list[str]
    rockets: dict[str, list[str]]
    sites: dict[str, list[str]]


# =============================================================================
# Upcoming Launch Prediction Endpoint (/api/predict/upcoming)
# =============================================================================

class UpcomingPredictRow(BaseModel):
    """Single upcoming launch prediction row."""
    name: str
    provider: str
    rocket: str
    pad: str
    orbit: str
    status: str
    net: str
    p_success: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Success probability; null if insufficient history"
    )
    verdict: str | None = Field(
        default=None, description="Likely success / Probable success / Elevated risk; null if insufficient history"
    )
    confidence: str | None = Field(
        default=None, description="High / Medium / Low; null if insufficient history"
    )


class UpcomingPredictResponse(ApiResponse):
    """Response for the upcoming launch prediction endpoint."""
    data: list[UpcomingPredictRow]


class PredictOptionsResponse(ApiResponse):
    data: PredictOptionsData


class PredictRecord(BaseModel):
    """Reference record for a prediction factor."""
    name: str
    launches: int
    rate: float


class PredictRecords(BaseModel):
    """Records backing the prediction."""
    org: PredictRecord
    rocket: PredictRecord
    site: PredictRecord


class PredictFactor(BaseModel):
    """Factor contribution to prediction."""
    name: str
    impact: float


class PredictData(BaseModel):
    """ML prediction result."""
    p_fail: float = Field(..., ge=0.0, le=1.0)
    p_success: float = Field(..., ge=0.0, le=1.0)
    verdict: str = Field(..., description="Likely success / Probable success / Elevated risk")
    confidence: str = Field(..., description="High / Medium / Low")
    records: PredictRecords
    factors: list[PredictFactor]


class PredictResponse(ApiResponse):
    data: PredictData


class WhatIfRow(BaseModel):
    """What-if scenario row."""
    change: str
    p_success: float


class WhatIfData(BaseModel):
    """Sensitivity analysis result."""
    base: float
    rows: list[WhatIfRow]


class PredictWhatIfResponse(ApiResponse):
    data: WhatIfData


# =============================================================================
# Live API Endpoints
# =============================================================================

# Launches
class LaunchItem(BaseModel):
    """Single upcoming/recent launch."""
    name: str
    provider: str
    rocket: str
    pad: str
    orbit: str | None = None
    status: str
    net: str  # ISO timestamp


class LaunchesListResponse(ApiResponse):
    data: list[LaunchItem]


class NextLaunchResponse(ApiResponse):
    data: Optional[LaunchItem] = None


# ISS
class ISSPositionData(BaseModel):
    latitude: float
    longitude: float
    velocity_kmh: int
    altitude_km: float


class ISSPositionResponse(ApiResponse):
    data: ISSPositionData


class ISSCrewData(BaseModel):
    count: int
    names: list[str]


class ISSCrewResponse(ApiResponse):
    data: ISSCrewData


# NASA APOD
class APODData(BaseModel):
    title: str
    date: str
    url: str
    explanation: str


class APODResponse(ApiResponse):
    data: APODData


# NASA Asteroids
class AsteroidData(BaseModel):
    name: str
    date: str
    diameter_m: int
    velocity_kmh: int
    miss_km: int
    hazardous: bool


class AsteroidsResponse(ApiResponse):
    data: list[AsteroidData]


# NASA Flares
class FlareData(BaseModel):
    class_: str = Field(..., alias="class")
    net: str
    region: str = ""


class FlaresResponse(ApiResponse):
    data: list[FlareData]


# SpaceX
class SpaceXRocket(BaseModel):
    name: str
    height_m: Optional[float] = None
    mass_kg: Optional[int] = None
    stages: Optional[int] = None
    first_flight: str
    success_rate: float


class SpaceXOverviewResponse(ApiResponse):
    data: list[SpaceXRocket]


class SpaceXLaunchYear(BaseModel):
    years: list[int]
    success: list[int]
    failure: list[int]


class SpaceXPad(BaseModel):
    pad: str
    launches: int


class SpaceXLaunchesData(BaseModel):
    years: list[int]
    success: list[int]
    failure: list[int]
    pads: list[SpaceXPad]
    kpis: dict[str, Any] | None = None
    recent: list[dict[str, Any]] | None = None


class SpaceXLaunchesResponse(ApiResponse):
    data: SpaceXLaunchesData


class SpaceXLandingsData(BaseModel):
    years: list[int]
    attempts: list[int]
    landed: list[int]
    reused: list[int]


class SpaceXLandingsResponse(ApiResponse):
    data: SpaceXLandingsData


# =============================================================================
# Model Endpoints
# =============================================================================

class ModelMetaData(BaseModel):
    """Model metadata from meta.json."""
    best_model: str
    trained_on: str
    data_range: list[int]
    test_split: str  # "Newest 20% of launches"
    target: str
    dataset_kind: str
    rows_total: int
    include_year: bool
    threshold: Optional[float] = None


class ModelMetaResponse(ApiResponse):
    data: ModelMetaData


class ModelMetricsRow(BaseModel):
    """Single model metrics row."""
    model: str
    precision: float
    recall: float
    f1: float
    roc_auc: float
    pr_auc: float
    threshold: Optional[float] = None
    is_baseline: bool = False


class ModelMetricsResponse(ApiResponse):
    data: list[ModelMetricsRow]


class ModelCurvesData(BaseModel):
    """ROC/PR curves and confusion matrix."""
    roc: dict[str, list[float]]
    pr: dict[str, list[float]]
    confusion: dict[str, int]


class ModelCurvesResponse(ApiResponse):
    data: ModelCurvesData


class FeatureImportanceRow(BaseModel):
    feature: str
    value: float


class ModelImportanceResponse(ApiResponse):
    data: list[FeatureImportanceRow]


# =============================================================================
# Export all models for easy importing
# =============================================================================
__all__ = [
    # Common
    "Meta",
    "ApiResponse",
    "ErrorResponse",
    # Health
    "HealthResponse",
    "HealthData",
    "ModelStatus",
    "SourceStatus",
    # Stats
    "StatsSummaryResponse",
    "StatsSummaryData",
    # History
    "HistoryLaunchesResponse",
    "HistoryLaunchesData",
    "LaunchRow",
    # Charts
    "LaunchesPerYearResponse",
    "LaunchesPerYearData",
    "SuccessTrendResponse",
    "SuccessTrendData",
    "RocketsResponse",
    "RocketStat",
    "CountriesResponse",
    "CountryStat",
    # Organisations
    "OrganisationsResponse",
    "OrganisationSummary",
    "OrganisationDetailResponse",
    "OrganisationDetailData",
    # Compare
    "CompareResponse",
    "CompareOrg",
    "CompareSeries",
    # Predict
    "PredictOptionsResponse",
    "PredictOptionsData",
    "PredictResponse",
    "PredictData",
    "PredictRecords",
    "PredictRecord",
    "PredictFactor",
    "PredictWhatIfResponse",
    "WhatIfData",
    "WhatIfRow",
    # Live - Launches
    "LaunchesListResponse",
    "LaunchItem",
    "NextLaunchResponse",
    # Live - ISS
    "ISSPositionResponse",
    "ISSPositionData",
    "ISSCrewResponse",
    "ISSCrewData",
    # Live - NASA
    "APODResponse",
    "APODData",
    "AsteroidsResponse",
    "AsteroidData",
    "FlaresResponse",
    "FlareData",
    # Live - SpaceX
    "SpaceXOverviewResponse",
    "SpaceXRocket",
    "SpaceXLaunchesResponse",
    "SpaceXLaunchesData",
    "SpaceXPad",
    "SpaceXLaunchYear",
    "SpaceXLandingsResponse",
    "SpaceXLandingsData",
    # Model
    "ModelMetaResponse",
    "ModelMetaData",
    "ModelMetricsResponse",
    "ModelMetricsRow",
    "ModelCurvesResponse",
    "ModelCurvesData",
    "ModelImportanceResponse",
    "FeatureImportanceRow",
]
