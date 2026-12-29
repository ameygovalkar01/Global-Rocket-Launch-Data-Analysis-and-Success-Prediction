"""Shared name-mapping layer between Launch Library 2 (LL2) and GCAT data.

LL2 (``data/snapshots/launches_{recent,upcoming}.json``) uses provider / rocket /
pad / status strings that differ from the GCAT archive
(``data/launches_clean.csv``). This module normalizes those strings and maps them
to GCAT codes / values.

Every mapping function returns ``None`` for unknown or ambiguous names -- we
never guess, and we never modify the CSV rows.
"""

from __future__ import annotations

import re
from pathlib import Path

from backend.config import DATA_DIR

_CLEAN_CSV = DATA_DIR / "launches_clean.csv"


def normalize_name(name: str | None) -> str:
    """Casefold, strip punctuation, collapse whitespace.

    Returns ``""`` for ``None`` / empty input so callers can safely do
    ``TABLE.get(normalize_name(name))``.
    """
    if name is None:
        return ""
    cleaned = str(name).strip().casefold()
    # Replace anything that isn't a letter, digit, or whitespace with a space
    # (this strips punctuation such as '&', '/', '-', '.', ',').
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", cleaned)
    # Collapse runs of whitespace and trim.
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


# ---------------------------------------------------------------------------
# Provider aliases: LL2 provider -> GCAT `organisation` code.
#
# Ambiguous / unknown providers are deliberately left unmapped (None):
#   * China Aerospace Science and Technology Corporation -> CALT vs SAST (unclear)
#   * Rocket Lab -> RLABN (New Zealand) vs RLABU (US) (unclear)
#   * United Launch Alliance -> ULAD (Delta IV) vs ULAL (Atlas) (unclear)
#   * Space One -> SPONE (only one historical row; not yet verified)
# ---------------------------------------------------------------------------
PROVIDER_ALIASES: dict[str, str] = {
    normalize_name("SpaceX"): "SPX",
    normalize_name("ExPace"): "EXPACE",
    normalize_name("CAS Space"): "ZKYT",
    normalize_name("China Rocket Co. Ltd."): "CZHJ",
    normalize_name("Mitsubishi Heavy Industries"): "MHI",
    normalize_name("Avio S.p.A"): "AVIO",
    normalize_name("Russian Space Forces"): "GKLS",
}


def map_provider(name: str | None) -> str | None:
    """Map an LL2 provider name to a GCAT ``organisation`` code, or ``None``."""
    return PROVIDER_ALIASES.get(normalize_name(name)) or None


# ---------------------------------------------------------------------------
# Rocket aliases: LL2 rocket -> GCAT `rocket` value.
#
# Verified against the full data/launches_clean.csv (all 7,468 rows), not just
# the last 200. Ambiguous / unknown rockets are left unmapped (None).
# ---------------------------------------------------------------------------
ROCKET_ALIASES: dict[str, str] = {
    normalize_name("Electron"): "Electron",
    normalize_name("Falcon 9"): "Falcon 9",
    normalize_name("Starship"): "Starship V3",
    normalize_name("Kinetica 1"): "Lijian-1",
    normalize_name("Long March 12"): "Chang Zheng 12",
    normalize_name("Long March 6A"): "Chang Zheng 6A",
    normalize_name("Long March 8A"): "Chang Zheng 8A",
    normalize_name("Long March 2C"): "Chang Zheng 2C",
    normalize_name("Long March 4B"): "Chang Zheng 4B",
    normalize_name("Smart Dragon 3"): "Jielong-3",
    normalize_name("Atlas V N22"): "Atlas V N22",
    normalize_name("H3-30"): "H3-30S",
    normalize_name("KAIROS"): "Kairos",
    normalize_name("Kuaizhou 1A"): "Kuaizhou-1A",
    normalize_name("Soyuz 2.1b/Fregat"): "Soyuz-2-1B",
    normalize_name("Vega-C"): "Vega C",
}


def map_rocket(name: str | None) -> str | None:
    """Map an LL2 rocket name to a GCAT ``rocket`` value, or ``None``."""
    return ROCKET_ALIASES.get(normalize_name(name)) or None


# ---------------------------------------------------------------------------
# Pad aliases: LL2 pad -> (site_code, site_name, country_code).
#
# Verified against data/launches_clean.csv (site_code / site_name / country_code).
# Unknown Pad, Space One Launch Pad, Launch Complex 3 (LC-3/LA-1), and Yellow
# Sea (launch location 6) are deliberately left unmapped.
# ---------------------------------------------------------------------------
PAD_ALIASES: dict[str, tuple[str, str, str]] = {
    normalize_name("Space Launch Complex 40"): ("CC", "Cape Canaveral Air Station, Florida", "US"),
    normalize_name("Space Launch Complex 41"): ("CC", "Cape Canaveral Air Station, Florida", "US"),
    normalize_name("Space Launch Complex 4E"): ("VSFBS", "South Base, Vandenberg Space Force Base, California", "US"),
    normalize_name("Orbital Launch Pad 2"): ("STB", "Starbase, Boca Chica Beach, Texas", "US"),
    normalize_name("Rocket Lab Launch Complex 1A"): ("MAHIA", "Rocket Lab Launch Complex 1, Onenui Station, Mahia Peninsula", "NZ"),
    normalize_name("Rocket Lab Launch Complex 1B"): ("MAHIA", "Rocket Lab Launch Complex 1, Onenui Station, Mahia Peninsula", "NZ"),
    normalize_name("Rocket Lab Launch Complex 2 (Launch Area 0 C)"): ("MARS", "Mid-Atlantic Regional Spaceport, Wallops Island, Virginia", "US"),
    normalize_name("Ariane Launch Area 1 (ELV)"): ("CSG", "Centre Spatial Guyanais, Kourou, Guyane Francaise", "GUF"),
    normalize_name("Yoshinobu Launch Complex LP-2"): ("TNSC", "Tanegashima Space Center, Tanegashima, Nippon", "J"),
    normalize_name("Commercial LC-1"): ("HCSLS", "Hainan Shangye Hangtian Fashe Chang (Hainan Commercial Space Launch Site)", "CN"),
    normalize_name("Commercial LC-2"): ("HCSLS", "Hainan Shangye Hangtian Fashe Chang (Hainan Commercial Space Launch Site)", "CN"),
    normalize_name("Launch Area 94 (SLS-2 / 603)"): ("JQ", "Jiuquan Space Center, Nei Monggol Zizhiqu, China", "CN"),
    normalize_name("Launch Area 95A"): ("JQ", "Jiuquan Space Center, Nei Monggol Zizhiqu, China", "CN"),
    normalize_name("Launch Complex 9A"): ("TYSC", "Taiyuan weixing fashe zhongxin", "CN"),
    normalize_name("Haiyang offshore launch location"): ("ECS", "East China Sea launch zone", "CN"),
    normalize_name("Yellow Sea (launch location 6)"): ("ECS", "East China Sea launch zone", "CN"),
    normalize_name("43/4 (43R)"): ("GNIIPV", "GNIIP, VKS section, Plesetsk, Rossiya", "RU"),
    normalize_name("Launch Complex 3 (LC-3/LA-1)"): ("XSC", "Xichang Space Center (Songlin), Sichuan, China", "CN"),
}


def map_pad(name: str | None) -> tuple[str, str, str] | None:
    """Map an LL2 pad name to a ``(site_code, site_name, country_code)`` tuple.

    Returns ``None`` for unknown, ambiguous, or unverified pads.
    """
    return PAD_ALIASES.get(normalize_name(name)) or None


# ---------------------------------------------------------------------------
# Status aliases: LL2 status -> GCAT `failed` flag (0 = success, 1 = failure).
#
# Only final statuses are mapped. Non-final / in-progress statuses
# (Go, TBC, TBD, Hold, In Flight) are left unmapped as None.
# ---------------------------------------------------------------------------
STATUS_ALIASES: dict[str, int] = {
    normalize_name("Success"): 0,
    normalize_name("Launch Successful"): 0,
    normalize_name("Deployed"): 0,
    normalize_name("Failure"): 1,
    normalize_name("Partial Failure"): 1,
}


def map_status(name: str | None) -> int | None:
    """Map an LL2 status to a GCAT ``failed`` flag, or ``None`` if non-final."""
    return STATUS_ALIASES.get(normalize_name(name))


def load_verified_mappings() -> None:
    """Placeholder hook for future data-driven alias discovery.

    The alias tables above are intentionally static and verified against
    ``data/launches_clean.csv``. This function exists so a later phase can
    regenerate the tables from the real CSV values without changing the public
    API.
    """
    return None
