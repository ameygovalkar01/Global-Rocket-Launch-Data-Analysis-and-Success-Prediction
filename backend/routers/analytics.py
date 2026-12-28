"""Historical launch analytics, filtering, comparison, and chart endpoints."""
from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import Response

import pandas as pd

from backend.data.loader import filter_launches, get_dataset, get_non_orbital_dataset, org_summary_row
from backend.schemas import (
    ApiResponse,
    CompareResponse,
    CountriesResponse,
    CountryStat,
    HistoryLaunchesResponse,
    LaunchesPerYearResponse,
    OrganisationDetailResponse,
    OrganisationSummary,
    OrganisationsResponse,
    RocketStat,
    RocketsResponse,
    StatsSummaryResponse,
    SuccessTrendResponse,
)
from backend.services.api_client import make_meta

router = APIRouter(tags=["analytics"])


def _ds_meta(meta: dict[str, Any]) -> dict[str, Any]:
    label = "live" if meta["kind"] in {"gcat_csv", "kaggle_csv", "kaggle_json"} else "snapshot"
    note = f"{meta['kind']} ({meta['rows']} launches)"
    return make_meta(label, note=note)


@router.get("/stats/summary", response_model=StatsSummaryResponse)
def stats_summary(include_suborbital: bool = Query(default=False)) -> StatsSummaryResponse:
    df, meta = get_dataset()
    if include_suborbital:
        non_orb = get_non_orbital_dataset()
        if not non_orb.empty:
            df = pd.concat([df, non_orb], ignore_index=True)
    elif "flight_profile" in df.columns:
        df = df[df["flight_profile"] != "suborbital"]
    return StatsSummaryResponse(
        data={
            "launches": int(len(df)),
            "organisations": int(df["org"].nunique()),
            "countries": int(df["country"].nunique()),
            "success_rate": round(float(1.0 - df["failed"].mean()), 4) if len(df) else 0.0,
            "year_min": int(df["year"].min()) if len(df) else 0,
            "year_max": int(df["year"].max()) if len(df) else 0,
        },
        meta=_ds_meta(meta),
    )


@router.get("/history/launches", response_model=HistoryLaunchesResponse)
def history_launches(
    y0: int | None = Query(default=None),
    y1: int | None = Query(default=None),
    country: str | None = Query(default=None),
    org: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=15, ge=1, le=10000),
    format: str = Query(default="json"),
    include_suborbital: bool = Query(default=False),
) -> HistoryLaunchesResponse | Response:
    df, meta = get_dataset()
    if include_suborbital:
        non_orb = get_non_orbital_dataset()
        if not non_orb.empty:
            df = pd.concat([df, non_orb], ignore_index=True)
    elif "flight_profile" in df.columns:
        df = df[df["flight_profile"] != "suborbital"]
    sub = filter_launches(df, y0=y0, y1=y1, country=country, org=org, outcome=outcome, category=category, q=q)
    ordered = sub.sort_values("date", ascending=False)

    if format.lower() == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["date", "org", "rocket", "site", "country", "outcome", "flight_profile", "launch_tag", "launch_category"])
        for row in ordered.itertuples(index=False):
            writer.writerow([row.date, row.org, row.rocket, row.site, row.country, "Failure" if row.failed else "Success", getattr(row, "flight_profile", "orbital"), getattr(row, "launch_tag", ""), getattr(row, "launch_category", "orbital")])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=launches.csv"},
        )

    total = int(len(ordered))
    start = (page - 1) * size
    chunk = ordered.iloc[start : start + size]
    rows = [
        {
            "date": row.date,
            "org": row.org,
            "rocket": row.rocket,
            "site": row.site,
            "country": row.country,
            "outcome": "Failure" if row.failed else "Success",
            "flight_profile": getattr(row, "flight_profile", "orbital"),
            "launch_tag": getattr(row, "launch_tag", ""),
            "launch_category": getattr(row, "launch_category", "orbital"),
        }
        for row in chunk.itertuples(index=False)
    ]
    return HistoryLaunchesResponse(
        data={"total": total, "page": page, "size": size, "rows": rows},
        meta=_ds_meta(meta),
    )


@router.get("/charts/launches-per-year", response_model=LaunchesPerYearResponse)
def launches_per_year(
    y0: int | None = Query(default=None),
    y1: int | None = Query(default=None),
    country: str | None = Query(default=None),
    org: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    q: str | None = Query(default=None),
    include_suborbital: bool = Query(default=False),
) -> LaunchesPerYearResponse:
    df, meta = get_dataset()
    if include_suborbital:
        non_orb = get_non_orbital_dataset()
        if not non_orb.empty:
            df = pd.concat([df, non_orb], ignore_index=True)
    elif "flight_profile" in df.columns:
        df = df[df["flight_profile"] != "suborbital"]
    sub = filter_launches(df, y0=y0, y1=y1, country=country, org=org, outcome=outcome, q=q)
    if sub.empty:
        return LaunchesPerYearResponse(
            data={"years": [], "success": [], "failure": []},
            meta=_ds_meta(meta),
        )

    lo, hi = int(sub["year"].min()), int(sub["year"].max())
    years = list(range(lo, hi + 1))
    grouped = sub.groupby("year")["failed"].agg(["count", "sum"]).to_dict("index")
    success = [int(grouped[y]["count"] - grouped[y]["sum"]) if y in grouped else 0 for y in years]
    failure = [int(grouped[y]["sum"]) if y in grouped else 0 for y in years]
    return LaunchesPerYearResponse(
        data={"years": years, "success": success, "failure": failure},
        meta=_ds_meta(meta),
    )


@router.get("/charts/success-trend", response_model=SuccessTrendResponse)
def success_trend() -> SuccessTrendResponse:
    df, meta = get_dataset()
    if df.empty:
        return SuccessTrendResponse(
            data={"years": [], "rate": []},
            meta=_ds_meta(meta),
        )

    lo, hi = int(df["year"].min()), int(df["year"].max())
    years = list(range(lo, hi + 1))
    rates: list[float] = []
    for y in years:
        win = df[(df["year"] >= y - 4) & (df["year"] <= y)]
        rates.append(round(float(1.0 - win["failed"].mean()), 4) if len(win) else 0.0)
    return SuccessTrendResponse(
        data={"years": years, "rate": rates},
        meta=_ds_meta(meta),
    )


@router.get("/charts/rockets", response_model=RocketsResponse)
def top_rockets() -> RocketsResponse:
    df, meta = get_dataset()
    agg = (
        df.groupby("rocket", sort=False)["failed"]
        .agg(launches="count", fails="sum")
        .sort_values("launches", ascending=False)
        .head(10)
    )
    data = [
        {
            "name": name,
            "launches": int(row.launches),
            "rate": round(float(1.0 - row.fails / row.launches), 4),
        }
        for name, row in agg.iterrows()
    ]
    return RocketsResponse(data=data, meta=_ds_meta(meta))


@router.get("/countries", response_model=CountriesResponse)
def countries() -> CountriesResponse:
    df, meta = get_dataset()
    agg = (
        df.groupby("country", sort=False)["failed"]
        .agg(launches="count", fails="sum")
        .sort_values("launches", ascending=False)
    )
    data = [
        {
            "country": name,
            "launches": int(row.launches),
            "rate": round(float(1.0 - row.fails / row.launches), 4),
        }
        for name, row in agg.iterrows()
    ]
    return CountriesResponse(data=data, meta=_ds_meta(meta))


@router.get("/organisations", response_model=OrganisationsResponse)
def organisations() -> OrganisationsResponse:
    df, meta = get_dataset()
    rows = [org_summary_row(str(name), grp) for name, grp in df.groupby("org", sort=False)]
    rows.sort(key=lambda r: r["launches"], reverse=True)
    return OrganisationsResponse(data=rows, meta=_ds_meta(meta))


@router.get("/organisations/{name:path}", response_model=OrganisationDetailResponse)
def organisation_detail(name: str) -> OrganisationDetailResponse:
    df, meta = get_dataset()
    grp = df[df["org"] == name]
    return OrganisationDetailResponse(
        data=org_summary_row(name, grp) if len(grp) else None,
        meta=_ds_meta(meta),
    )


@router.get("/compare", response_model=CompareResponse)
def compare_orgs(orgs: str = Query(default="")) -> CompareResponse:
    df, meta = get_dataset()
    selected = [o.strip() for o in orgs.split(",") if o.strip()]
    sel_df = df[df["org"].isin(selected)]
    years = list(range(int(sel_df["year"].min()), int(sel_df["year"].max()) + 1)) if len(sel_df) else []

    out: list[dict[str, Any]] = []
    for name in selected:
        grp = df[df["org"] == name]
        row = org_summary_row(name, grp)
        by_year = grp.groupby("year")["failed"].agg(["count", "sum"]).to_dict("index")
        yr_launches = [int(by_year[y]["count"]) if y in by_year else 0 for y in years]
        yr_rate = [
            round(float(1.0 - by_year[y]["sum"] / by_year[y]["count"]), 4) if y in by_year else None
            for y in years
        ]
        out.append(
            {
                **row,
                "years_active": int(grp["year"].nunique()),
                "series": {"years": years, "launches": yr_launches, "rate": yr_rate},
            }
        )
    return CompareResponse(data=out, meta=_ds_meta(meta))
