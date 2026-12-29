"""Unified external API client: cache -> circuit breaker -> rate guard -> HTTP (per-provider timeouts, 2 retries) -> disk snapshot fallback."""
from __future__ import annotations

import html
import json
import math
import re
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx

from backend.config import DATA_SNAPSHOTS_DIR, NASA_API_KEY, SAMPLE_EXTERNAL_PATH
from backend.errors import APIError, REQUEST_ID
from backend.services.cache import TTLCache
from backend.services.circuit_breaker import CircuitBreaker
from backend.services.rate_limit import RateLimiter

USER_AGENT = "rocket-launch-analytics/1.0"
MAX_RETRIES = 2

# Per-provider timeouts (total, connect). Used by guard_key.
FETCHER_TIMEOUTS: dict[str, httpx.Timeout] = {
    "iss_position": httpx.Timeout(4.5, connect=3.0),
    "iss": httpx.Timeout(4.5, connect=3.0),
    "nasa_apod": httpx.Timeout(4.0, connect=3.0),
    "ll2": httpx.Timeout(10.0, connect=5.0),
    "nasa": httpx.Timeout(10.0, connect=5.0),
    "spacex": httpx.Timeout(15.0, connect=5.0),
    "iss_crew": httpx.Timeout(10.0, connect=5.0),
}

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)

CACHE = TTLCache()
RATE_LIMITER = RateLimiter()
BREAKER = CircuitBreaker(failure_threshold=3, cooldown_seconds=600)

# Configure per-provider hourly call budgets
RATE_LIMITER.configure("ll2", max_calls=12, window_seconds=3600)       # LL2 limit is 15/hour
RATE_LIMITER.configure("nasa", max_calls=24, window_seconds=3600)      # DEMO_KEY is 30/hour
RATE_LIMITER.configure("iss", max_calls=120, window_seconds=60)        # gentle per-second cap
RATE_LIMITER.configure("iss_crew", max_calls=20, window_seconds=3600)
RATE_LIMITER.configure("spacex", max_calls=12, window_seconds=3600)

_SOURCE_STATUS: dict[str, dict[str, Any]] = {}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_meta(source: str, fetched_at: str | None = None, age_seconds: int = 0, note: str = "") -> dict[str, Any]:
    """Create a meta dict including the source for X-Data-Source response header.

    Returns a dict with keys: source, fetched_at, age_seconds, note.
    The caller is responsible for propagating the "source" value as the
    X-Data-Source response header via the logging/middleware layer.
    """
    return {
        "source": source,
        "fetched_at": fetched_at or utc_iso(),
        "age_seconds": max(0, int(age_seconds)),
        "note": note,
    }


def _register_default_sources() -> None:
    nasa_limit = "DEMO_KEY 30/h" if NASA_API_KEY == "DEMO_KEY" else "1000 / hour"
    defaults = [
        ("spacex", "SpaceX API", "Static snapshot (archive)"),
        ("ll2", "Launch Library 2", "15 / hour (guard 12)"),
        ("nasa_apod", "NASA APOD", nasa_limit),
        ("nasa_neows", "NASA NeoWs", nasa_limit),
        ("nasa_donki", "NASA DONKI", nasa_limit),
        ("iss_pos", "ISS position", "5s TTL"),
        ("iss_crew", "ISS Crew (People in Space)", "6h TTL"),
    ]
    for sid, name, limit in defaults:
        _SOURCE_STATUS.setdefault(
            sid,
            {
                "name": name,
                "status": "ok" if sid == "spacex" else "idle",
                "mode": "snapshot",
                "updated": utc_iso(),
                "limit": limit,
            },
        )


_register_default_sources()


def source_statuses() -> list[dict[str, Any]]:
    return list(_SOURCE_STATUS.values())


def _resolve_sample_timestamps(obj: Any) -> Any:
    if isinstance(obj, list):
        return [_resolve_sample_timestamps(item) for item in obj]
    if isinstance(obj, dict):
        out = {k: _resolve_sample_timestamps(v) for k, v in obj.items()}
        now = utc_now()
        if "in_hours" in obj and obj["in_hours"] is not None:
            out["net"] = utc_iso(now + timedelta(hours=float(obj["in_hours"])))
        elif "ago_hours" in obj and obj["ago_hours"] is not None:
            out["net"] = utc_iso(now - timedelta(hours=float(obj["ago_hours"])))
        return out
    return obj


def _snapshot_path(cache_key: str) -> Path:
    return DATA_SNAPSHOTS_DIR / f"{cache_key}.json"


def read_disk_snapshot(cache_key: str) -> tuple[Any, str, str] | None:
    path = _snapshot_path(cache_key)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload["data"], payload.get("fetched_at", utc_iso()), payload.get("note", "Disk snapshot")
    except Exception:
        return None


def write_disk_snapshot(cache_key: str, data: Any, fetched_at: str, note: str = "") -> None:
    DATA_SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    _snapshot_path(cache_key).write_text(
        json.dumps({"fetched_at": fetched_at, "note": note, "data": data}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_bundled_sample(sample_key: str) -> Any:
    if not SAMPLE_EXTERNAL_PATH.exists():
        return None
    raw = json.loads(SAMPLE_EXTERNAL_PATH.read_text(encoding="utf-8"))
    entry = raw.get(sample_key)
    if not entry:
        return None
    return _resolve_sample_timestamps(entry.get("data"))


async def _get_json(
    url: str,
    params: dict[str, Any] | None = None,
    timeout: httpx.Timeout | None = None,
    retry_guard_key: str | None = None,
    max_retries: int = MAX_RETRIES,
) -> Any:
    """HTTP GET with per-provider timeout (or custom timeout) and up to `max_retries` retries (never retrying 4xx)."""
    last_exc: Exception | None = None
    async with httpx.AsyncClient(
        timeout=timeout or FETCHER_TIMEOUTS.get(retry_guard_key, DEFAULT_TIMEOUT),
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    ) as client:
        for attempt in range(max_retries + 1):
            if attempt > 0 and retry_guard_key and not RATE_LIMITER.allow(retry_guard_key):
                break
            try:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if 400 <= exc.response.status_code < 500 or attempt >= max_retries:
                    break
            except Exception as exc:
                last_exc = exc
                if attempt >= max_retries:
                    break
    assert last_exc is not None
    raise last_exc


async def _get_text(
    url: str,
    timeout: httpx.Timeout | None = None,
    guard_key: str | None = None,
) -> str:
    """HTTP GET returning text with timeout (no 4xx retries)."""
    async with httpx.AsyncClient(
        timeout=timeout or FETCHER_TIMEOUTS.get(guard_key, DEFAULT_TIMEOUT),
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.text


@dataclass(frozen=True, slots=True)
class ExternalCallSpec:
    """Frozen specification for an external API call through the unified pipeline."""
    cache_key: str
    sample_key: str
    source_id: str
    source_name: str
    limit_desc: str
    ttl_seconds: int
    guard_key: str
    fetcher: Callable[[], Awaitable[Any]]
    live_mode: str = "cache"
    snapshot_only: bool = False


async def call_external(
    spec: ExternalCallSpec | None = None,
    *,
    cache_key: str | None = None,
    sample_key: str | None = None,
    source_id: str | None = None,
    source_name: str | None = None,
    limit_desc: str | None = None,
    ttl_seconds: int | None = None,
    guard_key: str | None = None,
    fetcher: Callable[[], Awaitable[Any]] | None = None,
    live_mode: str = "cache",
    snapshot_only: bool = False,
) -> dict[str, Any]:
    """Pipeline: in-memory TTL cache -> circuit breaker -> rate guard -> HTTP fetch -> disk snapshot -> bundled fallback.

    Accepts either a single ExternalCallSpec argument or the legacy keyword arguments.
    """
    # Backward compatibility: build spec from kwargs if not provided
    if spec is None:
        spec = ExternalCallSpec(
            cache_key=cache_key or "",
            sample_key=sample_key or "",
            source_id=source_id or "",
            source_name=source_name or "",
            limit_desc=limit_desc or "",
            ttl_seconds=ttl_seconds or 0,
            guard_key=guard_key or "",
            fetcher=fetcher,  # type: ignore[arg-type]
            live_mode=live_mode,
            snapshot_only=snapshot_only,
        )
    """Pipeline: in-memory TTL cache -> circuit breaker -> rate guard -> HTTP fetch -> disk snapshot -> bundled fallback."""
    # 1. Fresh in-memory cache
    fresh = CACHE.get_fresh(spec.cache_key)
    if fresh is not None:
        cached_source = "snapshot" if spec.live_mode == "snapshot" else "cache"
        return {
            "data": fresh.value,
            "meta": make_meta(cached_source, fresh.fetched_at_iso, fresh.age_seconds, f"Cached ({spec.source_name})"),
        }

    # Static snapshot-only sources (e.g. SpaceX archive since 2024) prefer disk snapshot before network
    if spec.snapshot_only:
        snap = read_disk_snapshot(spec.cache_key)
        if snap is not None:
            data, fetched_at, note = snap
            CACHE.set(spec.cache_key, data, fetched_at, spec.ttl_seconds)
            _SOURCE_STATUS[spec.source_id] = {
                "name": spec.source_name,
                "status": "ok",
                "mode": "snapshot",
                "updated": fetched_at,
                "limit": spec.limit_desc,
            }
            return {"data": data, "meta": make_meta("snapshot", fetched_at, 0, note or "Saved snapshot")}

    # 2. Circuit breaker + 3. Rate guard
    note = ""
    if BREAKER.is_open(spec.guard_key):
        note = "Circuit breaker open (cooling down)"
    elif not RATE_LIMITER.allow(spec.guard_key):
        note = "Rate-limit guard active"
    else:
        # 4. Call with timeout & retries
        try:
            data = await spec.fetcher()
            BREAKER.record_success(spec.guard_key)
            fetched_at = utc_iso()
            CACHE.set(spec.cache_key, data, fetched_at, spec.ttl_seconds)
            write_disk_snapshot(spec.cache_key, data, fetched_at, f"Fetched from {spec.source_name}")
            _SOURCE_STATUS[spec.source_id] = {
                "name": spec.source_name,
                "status": "ok",
                "mode": spec.live_mode,
                "updated": fetched_at,
                "limit": spec.limit_desc,
            }
            return {
                "data": data,
                "meta": make_meta(
                    "live" if spec.live_mode == "live" else "cache",
                    fetched_at,
                    0,
                    f"Fetched from {spec.source_name}",
                ),
            }
        except Exception as exc:
            BREAKER.record_failure(spec.guard_key)
            note = f"Fallback ({type(exc).__name__})"

    # 5a. Stale in-memory cache
    stale = CACHE.get(spec.cache_key)
    if stale is not None:
        _SOURCE_STATUS[spec.source_id] = {
            "name": spec.source_name,
            "status": "degraded",
            "mode": "cache",
            "updated": stale.fetched_at_iso,
            "limit": spec.limit_desc,
        }
        return {"data": stale.value, "meta": make_meta("cache", stale.fetched_at_iso, stale.age_seconds, note)}

    # 5b. Last disk snapshot copy
    snap = read_disk_snapshot(spec.cache_key)
    if snap is not None:
        data, fetched_at, snap_note = snap
        _SOURCE_STATUS[spec.source_id] = {
            "name": spec.source_name,
            "status": "ok" if spec.snapshot_only else "degraded",
            "mode": "snapshot",
            "updated": fetched_at,
            "limit": spec.limit_desc,
        }
        return {"data": data, "meta": make_meta("snapshot", fetched_at, 0, f"{snap_note}; {note}".strip("; "))}

    # 5c. Bundled sample external.json fallback — last tier: if even this is missing, all tiers failed
    bundled = _load_bundled_sample(spec.sample_key)
    if bundled is None:
        raise APIError(
            503,
            f"All sources unavailable for {spec.source_name}",
            source="error",
            note=f"live/cache/snapshot/bundled all failed ({note})",
        )
    fetched_at = utc_iso()
    _SOURCE_STATUS[spec.source_id] = {
        "name": spec.source_name,
        "status": "degraded",
        "mode": "snapshot",
        "updated": fetched_at,
        "limit": spec.limit_desc,
    }
    return {"data": bundled, "meta": make_meta("snapshot", fetched_at, 0, f"Bundled snapshot ({note})")}


# ---------------- Endpoint-specific external API wrappers ----------------

def map_ll2_launch(item: dict[str, Any]) -> dict[str, Any]:
    provider = (item.get("launch_service_provider") or {}).get("name") or "Unknown"
    rocket = ((item.get("rocket") or {}).get("configuration") or {}).get("name") or "Unknown"
    pad_obj = item.get("pad") or {}
    pad = pad_obj.get("name") or "Unknown"
    country = (pad_obj.get("location") or {}).get("country") or pad_obj.get("country") or {}
    orbit = ((item.get("mission") or {}).get("orbit") or {}).get("abbrev") or ""
    status_obj = item.get("status") or {}
    abbrev = status_obj.get("abbrev") or status_obj.get("name") or "TBD"
    return {
        "name": str(item.get("name") or f"{rocket} Mission"),
        "provider": str(provider),
        "rocket": str(rocket),
        "pad": str(pad),
        "country_code": str(country.get("alpha_3_code") or ""),
        "orbit": str(orbit),
        "status": str(abbrev),
        "net": str(item.get("net") or utc_iso()),
    }


async def fetch_upcoming_launches() -> dict[str, Any]:
    async def _fetch() -> list[dict[str, Any]]:
        payload = await _get_json(
            "https://ll.thespacedevs.com/2.3.0/launches/upcoming/",
            {"limit": 16, "mode": "normal"},
            retry_guard_key="ll2",
        )
        results = payload.get("results") if isinstance(payload, dict) else []
        return [map_ll2_launch(item) for item in (results or []) if isinstance(item, dict)]

    return await call_external(ExternalCallSpec(
        cache_key="launches_upcoming",
        sample_key="/launches/upcoming",
        source_id="ll2",
        source_name="Launch Library 2",
        limit_desc="15 / hour (guard 12)",
        ttl_seconds=1800,
        guard_key="ll2",
        fetcher=_fetch,
        live_mode="cache",
    ))


async def fetch_recent_launches() -> dict[str, Any]:
    async def _fetch() -> list[dict[str, Any]]:
        payload = await _get_json(
            "https://ll.thespacedevs.com/2.3.0/launches/previous/",
            {"limit": 12, "mode": "normal"},
            retry_guard_key="ll2",
        )
        results = payload.get("results") if isinstance(payload, dict) else []
        return [map_ll2_launch(item) for item in (results or []) if isinstance(item, dict)]

    return await call_external(ExternalCallSpec(
        cache_key="launches_recent",
        sample_key="/launches/recent",
        source_id="ll2",
        source_name="Launch Library 2",
        limit_desc="15 / hour (guard 12)",
        ttl_seconds=3600,
        guard_key="ll2",
        fetcher=_fetch,
        live_mode="cache",
    ))


async def fetch_next_launch() -> dict[str, Any]:
    res = await fetch_upcoming_launches()
    items = res.get("data") or []
    ordered = sorted(items, key=lambda x: x.get("net", ""))
    return {"data": ordered[0] if ordered else None, "meta": res["meta"]}
_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _pick_image_url(payload: dict[str, Any]) -> str:
    for key in ("hdurl", "url", "thumbnail_url"):
        val = str(payload.get(key) or "").split("?")[0]
        if val.startswith("https://") and val.lower().endswith(_IMAGE_EXTS):
            return str(payload[key])
    return ""


async def fetch_nasa_apod() -> dict[str, Any]:
    async def _fetch() -> dict[str, Any]:
        try:
            raw = await _get_json(
                "https://science.nasa.gov/wp-json/wp/v2/apod-basic",
                timeout=httpx.Timeout(4.0, connect=3.0),
            )
            payload = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else {})
            media_type = str(payload.get("media_type") or "image").lower()
            raw_url = str(payload.get("url") or "")
            thumb_url = str(payload.get("thumbnail_url") or "")
            img_url = _pick_image_url(payload) if media_type == "image" else thumb_url
            video_url = raw_url if media_type == "video" else ""
            raw_expl = str(payload.get("explanation") or "")
            clean_expl = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_expl)).strip()

            if img_url or video_url:
                return {
                    "title": str(payload.get("title") or "Astronomy Picture of the Day"),
                    "date": str(payload.get("date") or date.today().isoformat()),
                    "url": img_url,
                    "media_type": media_type,
                    "video_url": video_url,
                    "explanation": clean_expl,
                }
        except Exception as exc:
            print(f"[nasa_apod] primary fetch failed: {type(exc).__name__}: {exc}")


        # Fallback 1: Official NASA Image of the Day RSS feed (current, up-to-date images, no key required)
        try:
            rss_text = await _get_text("https://www.nasa.gov/feeds/iotd-feed/")
            root = ET.fromstring(rss_text)
            for item in root.findall(".//item"):
                enc = item.find("enclosure")
                href = str(enc.attrib.get("url") or "") if enc is not None else ""
                if not href.startswith("https://"):
                    continue
                title = html.unescape(item.findtext("title") or "NASA Image of the Day").strip()
                raw_desc = item.findtext("description") or ""
                desc = html.unescape(re.sub(r"<[^>]+>", "", raw_desc)).strip()
                pub = (item.findtext("pubDate") or "").strip()
                iso_date = date.today().isoformat()
                if pub:
                    try:
                        iso_date = parsedate_to_datetime(pub).date().isoformat()
                    except Exception:
                        pass
                return {
                    "title": title,
                    "date": iso_date,
                    "url": href,
                    "explanation": desc,
                }
        except Exception:
            pass

        # Fallback 2: Official NASA Image & Video Library search
        img_payload = await _get_json(
            "https://images-api.nasa.gov/search",
            {"q": "Webb galaxy", "media_type": "image", "year_start": "2024"},
        )
        items = (img_payload.get("collection") or {}).get("items") or []
        for it in items:
            meta = (it.get("data") or [{}])[0]
            link = (it.get("links") or [{}])[0]
            href = str(link.get("href") or "")
            if href.startswith("https://"):
                desc = str(meta.get("description") or "").strip()
                if len(desc) > 550:
                    desc = desc[:547].rsplit(" ", 1)[0] + "..."
                return {
                    "title": str(meta.get("title") or "NASA Space Telescope Image"),
                    "date": str(meta.get("date_created") or date.today().isoformat())[:10],
                    "url": href,
                    "explanation": desc,
                }
        raise RuntimeError("No NASA APOD or Image of the Day item available")

    return await call_external(ExternalCallSpec(
        cache_key="nasa_apod",
        sample_key="/nasa/apod",
        source_id="nasa_apod",
        source_name="NASA APOD",
        limit_desc="DEMO_KEY 30/h" if NASA_API_KEY == "DEMO_KEY" else "1000 / hour",
        ttl_seconds=21600,
        guard_key="nasa",
        fetcher=_fetch,
        live_mode="cache",
    ))


async def fetch_nasa_asteroids() -> dict[str, Any]:
    async def _fetch() -> list[dict[str, Any]]:
        start = date.today()
        end = start + timedelta(days=6)
        payload = await _get_json(
            "https://api.nasa.gov/neo/rest/v1/feed",
            {"start_date": start.isoformat(), "end_date": end.isoformat(), "api_key": NASA_API_KEY},
        )
        rows: list[dict[str, Any]] = []
        for day, neos in (payload.get("near_earth_objects") or {}).items():
            for neo in neos or []:
                est = (neo.get("estimated_diameter") or {}).get("meters") or {}
                d_min = float(est.get("estimated_diameter_min") or 0)
                d_max = float(est.get("estimated_diameter_max") or 0)
                approach = (neo.get("close_approach_data") or [{}])[0]
                vel = float((approach.get("relative_velocity") or {}).get("kilometers_per_hour") or 0)
                miss = float((approach.get("miss_distance") or {}).get("kilometers") or 0)
                rows.append(
                    {
                        "name": str(neo.get("name") or "").strip("() "),
                        "date": str(approach.get("close_approach_date") or day),
                        "diameter_m": round((d_min + d_max) / 2.0),
                        "velocity_kmh": round(vel),
                        "miss_km": round(miss),
                        "hazardous": bool(neo.get("is_potentially_hazardous_asteroid")),
                    }
                )
        rows.sort(key=lambda r: (r["date"], r["miss_km"]))
        return rows[:12]

    return await call_external(ExternalCallSpec(
        cache_key="nasa_asteroids",
        sample_key="/nasa/asteroids",
        source_id="nasa_neows",
        source_name="NASA NeoWs",
        limit_desc="DEMO_KEY 30/h" if NASA_API_KEY == "DEMO_KEY" else "1000 / hour",
        ttl_seconds=21600,
        guard_key="nasa",
        fetcher=_fetch,
        live_mode="cache",
    ))


async def fetch_nasa_flares() -> dict[str, Any]:
    async def _fetch() -> list[dict[str, Any]]:
        end = date.today()
        start = end - timedelta(days=30)
        payload = await _get_json(
             "https://ccmc.gsfc.nasa.gov/DONKI-API/get/FLR",
            {"startDate": start.isoformat(), "endDate": end.isoformat()},
        )
        rows: list[dict[str, Any]] = []
        for item in payload or []:
            reg = item.get("activeRegionNum")
            rows.append(
                {
                    "class": str(item.get("classType") or "Unknown"),
                    "net": str(item.get("peakTime") or item.get("beginTime") or utc_iso()),
                    "region": f"AR{reg}" if reg else "",
                }
            )
        rows.sort(key=lambda r: r["net"], reverse=True)
        return rows[:12]

    return await call_external(ExternalCallSpec(
        cache_key="nasa_flares",
        sample_key="/nasa/flares",
        source_id="nasa_donki",
        source_name="NASA DONKI",
        limit_desc="DEMO_KEY 30/h" if NASA_API_KEY == "DEMO_KEY" else "1000 / hour",
        ttl_seconds=21600,
        guard_key="nasa",
        fetcher=_fetch,
        live_mode="cache",
    ))


async def fetch_iss_position() -> dict[str, Any]:
    async def _fetch() -> dict[str, Any]:
        try:
            payload = await _get_json(
                "https://api.wheretheiss.at/v1/satellites/25544",
                timeout=httpx.Timeout(4.5, connect=3.0),
                max_retries=0,
            )
            return {
                "latitude": round(float(payload.get("latitude") or 0.0), 4),
                "longitude": round(float(payload.get("longitude") or 0.0), 4),
                "velocity_kmh": round(float(payload.get("velocity") or 27580)),
                "altitude_km": round(float(payload.get("altitude") or 420), 1),
            }
        except Exception:
            payload = await _get_json(
                "http://api.open-notify.org/iss-now.json",
                timeout=httpx.Timeout(3.5, connect=2.5),
            )
            pos = payload.get("iss_position") or {}
            return {
                "latitude": round(float(pos.get("latitude") or 0.0), 4),
                "longitude": round(float(pos.get("longitude") or 0.0), 4),
                "velocity_kmh": 27580,
                "altitude_km": 420.0,
            }

    res = await call_external(ExternalCallSpec(
        cache_key="iss_position",
        sample_key="/iss/position",
        source_id="iss_pos",
        source_name="ISS position",
        limit_desc="5s TTL",
        ttl_seconds=5,
        guard_key="iss",
        fetcher=_fetch,
        live_mode="live",
    ))
    if res["data"] is None:
        t = time.time()
        res = {
            "data": {
                "latitude": round(51.6 * math.sin(2 * math.pi * t / 5560.0), 4),
                "longitude": round(((t / 5560.0 * 360.0 - t / 86164.0 * 360.0) % 360.0 + 540.0) % 360.0 - 180.0, 4),
                "velocity_kmh": 27580,
                "altitude_km": 420,
            },
            "meta": make_meta("snapshot", note="Orbital estimate (ISS API offline)"),
        }
    return res


async def fetch_iss_crew() -> dict[str, Any]:
    async def _fetch() -> dict[str, Any]:
        try:
            payload = await _get_json(
                "https://corquaid.github.io/international-space-station-APIs/JSON/people-in-space.json"
            )
            people = payload.get("people") if isinstance(payload, dict) else []
            iss_names: list[str] = []
            seen: set[str] = set()
            for person in people or []:
                if not isinstance(person, dict) or person.get("iss") is not True:
                    continue
                name = str(person.get("name") or "").strip()
                if name and name not in seen:
                    seen.add(name)
                    iss_names.append(name)
            if iss_names:
                return {"count": len(iss_names), "names": iss_names}
        except Exception:
            pass

        # Secondary fallback: Launch Library 2 v2.3.0 active ISS expeditions, guarded by shared 12/h LL2 budget
        if not RATE_LIMITER.allow("ll2"):
            raise RuntimeError("LL2 rate-limit guard active")
        payload = await _get_json(
            "https://ll.thespacedevs.com/2.3.0/expeditions/",
            {"is_active": "true", "space_station": 4, "mode": "detailed"},
            retry_guard_key="ll2",
        )
        iss_names = []
        seen = set()
        results = payload.get("results") if isinstance(payload, dict) else []
        for expedition in results or []:
            if not isinstance(expedition, dict):
                continue
            for member in expedition.get("crew") or []:
                if not isinstance(member, dict):
                    continue
                astro = member.get("astronaut")
                if not isinstance(astro, dict):
                    continue
                name = str(astro.get("name") or "").strip()
                if name and name not in seen:
                    seen.add(name)
                    iss_names.append(name)
        if not iss_names:
            raise RuntimeError("No active ISS expedition crew returned from LL2")
        return {"count": len(iss_names), "names": iss_names}

    return await call_external(ExternalCallSpec(
        cache_key="iss_crew",
        sample_key="/iss/crew",
        source_id="iss_crew",
        source_name="ISS Crew (People in Space)",
        limit_desc="6h TTL",
        ttl_seconds=21600,
        guard_key="iss_crew",
        fetcher=_fetch,
        live_mode="cache",
    ))



# --- Auto-recomputing SpaceX CSV cache (Option 1) ---
_SPACEX_CSV_CACHE: dict[str, Any] = {"mtime_ns": None, "overview": None, "launches": None}

_SPACEX_SPECS = {
    "Falcon 1":     {"height_m": 22.25, "mass_kg": 30146,   "stages": 2, "first_flight": "2006-03-24"},
    "Falcon 9":     {"height_m": 70,    "mass_kg": 549054,  "stages": 2, "first_flight": "2010-06-04"},
    "Falcon Heavy": {"height_m": 70,    "mass_kg": 1420788, "stages": 2, "first_flight": "2018-02-06"},
    "Starship":     {"height_m": 121,   "mass_kg": 5000000, "stages": 2, "first_flight": "2023-04-20"},
}

_SPACEX_PAD_MAP = {
    "Cape Canaveral Air Station": "CCSFS SLC-40",
    "South Base": "Vandenberg SLC-4E",
    "NASA John F. Kennedy Space Center": "KSC LC-39A",
    "South Vandenberg AFB": "Vandenberg (South)",
    "US Army Kwajalein Atoll (USAKA)": "Kwajalein (Omelek)",
}


def _compute_spacex_from_csv() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    import csv
    from pathlib import Path

    csv_path = Path("data/launches_clean.csv")
    mtime_ns = csv_path.stat().st_mtime_ns
    if (
        _SPACEX_CSV_CACHE["mtime_ns"] == mtime_ns
        and _SPACEX_CSV_CACHE["overview"] is not None
        and _SPACEX_CSV_CACHE["launches"] is not None
    ):
        return _SPACEX_CSV_CACHE["overview"], _SPACEX_CSV_CACHE["launches"]

    by_year_ok: dict[int, int] = defaultdict(int)
    by_year_fail: dict[int, int] = defaultdict(int)
    by_year_total: dict[int, int] = defaultdict(int)
    pad_counts: dict[str, int] = defaultdict(int)
    rocket_total: dict[str, int] = defaultdict(int)
    rocket_ok: dict[str, int] = defaultdict(int)
    rows: list[dict[str, Any]] = []

    with csv_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            org = (row.get("organisation") or "").strip().upper()
            parent = (row.get("parent_org") or "").lower()
            if org != "SPX" and "spacex" not in parent:
                continue

            yr_str = (row.get("year") or "").strip()
            if not yr_str.isdigit():
                continue
            yr = int(yr_str)
            failed = (row.get("failed") or "0").strip() == "1"

            by_year_total[yr] += 1
            if failed:
                by_year_fail[yr] += 1
            else:
                by_year_ok[yr] += 1

            site_raw = (row.get("site_name") or row.get("site_code") or "Unknown").strip()
            site_short = site_raw.split(",")[0].strip() if "," in site_raw else site_raw
            site_clean = _SPACEX_PAD_MAP.get(site_short, site_short)
            pad_counts[site_clean] += 1

            rocket = (row.get("rocket") or "").strip()
            r_low = rocket.lower()
            if "falcon heavy" in r_low:
                fam = "Falcon Heavy"
            elif "falcon 9" in r_low:
                fam = "Falcon 9"
            elif "falcon 1" in r_low:
                fam = "Falcon 1"
            elif "starship" in r_low:
                fam = "Starship"
            else:
                fam = rocket
            if fam in _SPACEX_SPECS:
                rocket_total[fam] += 1
                if not failed:
                    rocket_ok[fam] += 1

            rows.append({
                "date": (row.get("date") or "").strip(),
                "rocket": rocket,
                "tag": (row.get("launch_tag") or row.get("mission") or "").strip(),
                "pad": site_clean,
                "failed": failed,
            })

    overview_rows = []
    for name, spec in _SPACEX_SPECS.items():
        if rocket_total[name] == 0:
            continue
        overview_rows.append({
            "name": name,
            "height_m": spec["height_m"],
            "mass_kg": spec["mass_kg"],
            "stages": spec["stages"],
            "first_flight": spec["first_flight"],
            "success_rate": round(rocket_ok[name] / rocket_total[name], 4),
        })
    overview_rows.sort(key=lambda x: x["first_flight"])

    rows.sort(key=lambda r: r["date"], reverse=True)
    total = len(rows)
    ok_count = sum(by_year_ok.values())
    all_years = sorted(set(by_year_ok) | set(by_year_fail))
    peak_yr, peak_cnt = max(by_year_total.items(), key=lambda kv: kv[1]) if by_year_total else (2026, 0)

    launches_data = {
        "years": all_years,
        "success": [by_year_ok[y] for y in all_years],
        "failure": [by_year_fail[y] for y in all_years],
        "pads": [
            {"pad": k, "launches": v}
            for k, v in sorted(pad_counts.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "kpis": {
            "total": total,
            "success_rate": round(ok_count / total, 4) if total else 0,
            "peak_year": peak_yr,
            "peak_count": peak_cnt,
            "launches_2026": by_year_total.get(2026, 0),
        },
        "recent": rows[:12],
    }

    _SPACEX_CSV_CACHE["mtime_ns"] = mtime_ns
    _SPACEX_CSV_CACHE["overview"] = overview_rows
    _SPACEX_CSV_CACHE["launches"] = launches_data
    return overview_rows, launches_data


def _spacex_meta(source_name: str = "launches_clean.csv") -> dict[str, Any]:
    from datetime import datetime, timezone
    return {
        "source": "live",
        "source_name": source_name,
        "mode": "live",
        "cached": False,
        "stale": False,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "age_seconds": 0,
        "note": "Auto-computed from launches_clean.csv",
    }


async def fetch_spacex_overview(force_refresh: bool = False) -> dict[str, Any]:
    overview, _ = _compute_spacex_from_csv()
    return {"data": overview, "meta": _spacex_meta()}


async def fetch_spacex_launches(force_refresh: bool = False) -> dict[str, Any]:
    _, launches = _compute_spacex_from_csv()
    return {"data": launches, "meta": _spacex_meta()}


async def fetch_spacex_landings(force_refresh: bool = False) -> dict[str, Any]:
    async def _fetch() -> dict[str, Any]:
        launches = await _get_json("https://api.spacexdata.com/v4/launches")
        attempts: dict[int, int] = defaultdict(int)
        landed: dict[int, int] = defaultdict(int)
        reused: dict[int, int] = defaultdict(int)

        for l in launches or []:
            if l.get("upcoming"):
                continue
            date_utc = l.get("date_utc") or ""
            if len(date_utc) < 4:
                continue
            yr = int(date_utc[:4])
            if yr < 2013:
                continue
            for core in l.get("cores") or []:
                if core.get("landing_attempt"):
                    attempts[yr] += 1
                    if core.get("landing_success"):
                        landed[yr] += 1
                if core.get("reused"):
                    reused[yr] += 1

        years = sorted(set(attempts) | set(landed) | set(reused))
        return {
            "years": years,
            "attempts": [attempts[y] for y in years],
            "landed": [landed[y] for y in years],
            "reused": [reused[y] for y in years],
        }

    return await call_external(ExternalCallSpec(
        cache_key="spacex_landings",
        sample_key="/spacex/landings",
        source_id="spacex",
        source_name="SpaceX API",
        limit_desc="Static snapshot (archive)",
        ttl_seconds=86400,
        guard_key="spacex",
        fetcher=_fetch,
        live_mode="snapshot",
        snapshot_only=not force_refresh,
    ))
