"""Refresh external API snapshots in data/snapshots/ and print one raw sample record per API."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import DATA_SNAPSHOTS_DIR, NASA_API_KEY
from backend.services.api_client import (
    _get_json,
    fetch_iss_crew,
    fetch_iss_position,
    fetch_nasa_apod,
    fetch_nasa_asteroids,
    fetch_nasa_flares,
    fetch_recent_launches,
    fetch_spaceflight_news,
    fetch_spacex_landings,
    fetch_spacex_launches,
    fetch_spacex_overview,
    fetch_upcoming_launches,
    utc_iso,
    write_disk_snapshot,
)


async def _print_one_raw_record(label: str, url: str, params: dict | None = None) -> None:
    try:
        raw = await _get_json(url, params)
        if isinstance(raw, dict) and "results" in raw:
            sample = (raw["results"] or [{}])[0]
        elif isinstance(raw, list):
            sample = raw[0] if raw else {}
        elif isinstance(raw, dict) and "near_earth_objects" in raw:
            first_day = next(iter(raw["near_earth_objects"].values()), [{}])
            sample = first_day[0] if first_day else {}
        else:
            sample = raw
        keys = list(sample.keys())[:10] if isinstance(sample, dict) else type(sample).__name__
        print(f"[RAW OK] {label}: keys={keys}")
    except Exception as exc:
        print(f"[RAW ERR] {label}: {type(exc).__name__}: {exc}")


async def main() -> None:
    DATA_SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Inspecting one raw record per external API ===")
    await _print_one_raw_record("ISS position", "https://api.wheretheiss.at/v1/satellites/25544")
    await _print_one_raw_record("LL2 upcoming", "https://ll.thespacedevs.com/2.3.0/launches/upcoming/", {"limit": 1, "mode": "normal"})
    await _print_one_raw_record("LL2 previous", "https://ll.thespacedevs.com/2.3.0/launches/previous/", {"limit": 1, "mode": "normal"})
    await _print_one_raw_record("NASA APOD", "https://api.nasa.gov/planetary/apod", {"api_key": NASA_API_KEY})
    await _print_one_raw_record("SpaceX rockets", "https://api.spacexdata.com/v4/rockets")
    await _print_one_raw_record("ISS crew", "https://corquaid.github.io/international-space-station-APIs/JSON/people-in-space.json")
    await _print_one_raw_record("Spaceflight News", "https://api.spaceflightnewsapi.net/v4/articles/", {"limit": 1})

    print("\n=== Saving normalized snapshots to data/snapshots/ ===")
    jobs = [
        ("launches_upcoming", fetch_upcoming_launches),
        ("launches_recent", fetch_recent_launches),
        ("nasa_apod", fetch_nasa_apod),
        ("nasa_asteroids", fetch_nasa_asteroids),
        ("nasa_flares", fetch_nasa_flares),
        ("iss_position", fetch_iss_position),
        ("iss_crew", fetch_iss_crew),
        ("spacex_overview", lambda: fetch_spacex_overview(force_refresh=True)),
        ("spacex_launches", lambda: fetch_spacex_launches(force_refresh=True)),
        ("spacex_landings", lambda: fetch_spacex_landings(force_refresh=True)),
        ("news", fetch_spaceflight_news),
    ]
    for name, fn in jobs:
        res = await fn()
        src = res["meta"]["source"]
        if res["data"] is not None:
            if name == "iss_crew" and not (isinstance(res["data"], dict) and res["data"].get("names")):
                print(f"  {name:20s} -> skipped empty crew snapshot")
                continue
            path = DATA_SNAPSHOTS_DIR / f"{name}.json"
            if not path.exists():
                write_disk_snapshot(name, res["data"], utc_iso(), "Fallback snapshot")
        print(f"  {name:20s} -> source={src} ({res['meta'].get('note', '')})")

    # Ensure SpaceX snapshots exist even when snapshot_only=True initially
    if not (DATA_SNAPSHOTS_DIR / "news.json").exists():
        sample_news = [
            {
                "title": "Orbital launch cadence reaches new annual record",
                "url": "https://www.spaceflightnewsapi.net/",
                "news_site": "Spaceflight News Snapshot",
                "published_at": utc_iso(),
                "summary": "Offline snapshot placeholder for Spaceflight News API v4.",
            }
        ]
        write_disk_snapshot("news", sample_news, utc_iso(), "Hand-made fallback snapshot")
        print("  wrote hand-made snapshot for news")


if __name__ == "__main__":
    asyncio.run(main())
