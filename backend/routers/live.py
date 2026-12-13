"""Live external space APIs (Launch Library 2, NASA Open APIs, ISS, SpaceX, Spaceflight News)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.schemas import (
    APODResponse,
    AsteroidsResponse,
    FlaresResponse,
    ISSCrewResponse,
    ISSPositionResponse,
    LaunchesListResponse,
    NextLaunchResponse,
    SpaceXLandingsResponse,
    SpaceXLaunchesResponse,
    SpaceXOverviewResponse,
)
from backend.services.api_client import (
    fetch_iss_crew,
    fetch_iss_position,
    fetch_nasa_apod,
    fetch_nasa_asteroids,
    fetch_nasa_flares,
    fetch_next_launch,
    fetch_recent_launches,
    fetch_spacex_landings,
    fetch_spacex_launches,
    fetch_spacex_overview,
    fetch_upcoming_launches,
)

router = APIRouter(tags=["live"])


@router.get("/launches/next", response_model=NextLaunchResponse)
async def launches_next() -> NextLaunchResponse:
    result = await fetch_next_launch()
    return NextLaunchResponse(**result)


@router.get("/launches/upcoming", response_model=LaunchesListResponse)
async def launches_upcoming() -> LaunchesListResponse:
    result = await fetch_upcoming_launches()
    return LaunchesListResponse(**result)


@router.get("/launches/recent", response_model=LaunchesListResponse)
async def launches_recent() -> LaunchesListResponse:
    result = await fetch_recent_launches()
    return LaunchesListResponse(**result)


@router.get("/iss/position", response_model=ISSPositionResponse)
async def iss_position() -> ISSPositionResponse:
    result = await fetch_iss_position()
    return ISSPositionResponse(**result)


@router.get("/iss/crew", response_model=ISSCrewResponse)
async def iss_crew() -> ISSCrewResponse:
    result = await fetch_iss_crew()
    return ISSCrewResponse(**result)


@router.get("/nasa/apod", response_model=APODResponse)
async def nasa_apod() -> APODResponse:
    result = await fetch_nasa_apod()
    return APODResponse(**result)


@router.get("/nasa/asteroids", response_model=AsteroidsResponse)
async def nasa_asteroids() -> AsteroidsResponse:
    result = await fetch_nasa_asteroids()
    return AsteroidsResponse(**result)


@router.get("/nasa/flares", response_model=FlaresResponse)
async def nasa_flares() -> FlaresResponse:
    result = await fetch_nasa_flares()
    return FlaresResponse(**result)


@router.get("/spacex/overview", response_model=SpaceXOverviewResponse)
async def spacex_overview() -> SpaceXOverviewResponse:
    result = await fetch_spacex_overview()
    return SpaceXOverviewResponse(**result)


@router.get("/spacex/launches", response_model=SpaceXLaunchesResponse)
async def spacex_launches() -> SpaceXLaunchesResponse:
    result = await fetch_spacex_launches()
    return SpaceXLaunchesResponse(**result)


@router.get("/spacex/landings", response_model=SpaceXLandingsResponse)
async def spacex_landings() -> SpaceXLandingsResponse:
    result = await fetch_spacex_landings()
    return SpaceXLandingsResponse(**result)
