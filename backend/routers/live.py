"""Live external space APIs (Launch Library 2, NASA Open APIs, ISS, SpaceX, Spaceflight News)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.services.api_client import (
    fetch_iss_crew,
    fetch_iss_position,
    fetch_nasa_apod,
    fetch_nasa_asteroids,
    fetch_nasa_flares,
    fetch_next_launch,
    fetch_recent_launches,
    fetch_spaceflight_news,
    fetch_spacex_landings,
    fetch_spacex_launches,
    fetch_spacex_overview,
    fetch_upcoming_launches,
)

router = APIRouter(tags=["live"])


@router.get("/launches/next")
async def launches_next() -> dict[str, Any]:
    return await fetch_next_launch()


@router.get("/launches/upcoming")
async def launches_upcoming() -> dict[str, Any]:
    return await fetch_upcoming_launches()


@router.get("/launches/recent")
async def launches_recent() -> dict[str, Any]:
    return await fetch_recent_launches()


@router.get("/iss/position")
async def iss_position() -> dict[str, Any]:
    return await fetch_iss_position()


@router.get("/iss/crew")
async def iss_crew() -> dict[str, Any]:
    return await fetch_iss_crew()


@router.get("/nasa/apod")
async def nasa_apod() -> dict[str, Any]:
    return await fetch_nasa_apod()


@router.get("/nasa/asteroids")
async def nasa_asteroids() -> dict[str, Any]:
    return await fetch_nasa_asteroids()


@router.get("/nasa/flares")
async def nasa_flares() -> dict[str, Any]:
    return await fetch_nasa_flares()


@router.get("/spacex/overview")
async def spacex_overview() -> dict[str, Any]:
    return await fetch_spacex_overview()


@router.get("/spacex/launches")
async def spacex_launches() -> dict[str, Any]:
    return await fetch_spacex_launches()


@router.get("/spacex/landings")
async def spacex_landings() -> dict[str, Any]:
    return await fetch_spacex_landings()


@router.get("/news")
async def news() -> dict[str, Any]:
    return await fetch_spaceflight_news()
