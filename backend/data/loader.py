"""Load, normalize, and cache the orbital launch archive for routers and ML."""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from backend.config import (
    DATA_RAW_DIR,
    LAUNCHES_CLEAN_PATH,
    LAUNCHES_NON_ORBITAL_PATH,
    LAUNCH_CSV_PATH,
    SAMPLE_LAUNCHES_PATH,
)
from backend.data.lookups import resolve_country, resolve_org, resolve_org_flag

_DATE_FORMATS = (
    "%a %b %d, %Y %H:%M",
    "%a %b %d, %Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
)


def _pick(low: dict[str, Any], *names: str) -> str:
    for name in names:
        val = low.get(name)
        if val not in (None, ""):
            return str(val).strip()
    return ""


def _parse_date(raw: str) -> str:
    cleaned = re.sub(r"\s+UTC$", "", raw.strip())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", cleaned)
    return match.group(0) if match else ""



def _classify_launch_category(launch_tag: str, flight_profile: str) -> str:
    """Classify a launch using GCAT launch_tag prefixes and flight_profile."""
    if flight_profile == "suborbital":
        return "suborbital"
    tag = (launch_tag or "").strip()
    if re.match(r"^\d{4}-E\d+", tag):
        return "experimental_prelaunch"
    if re.match(r"^\d{4}-U\d+", tag):
        return "unconfirmed_test"
    if re.match(r"^\d{4}-F\d+", tag):
        return "failure"
    return "orbital"


def load_launches_clean_csv(csv_path: Path) -> pd.DataFrame:
    """Load GCAT launches_clean.csv using parent_org (falling back to lookups.resolve_org for raw codes)."""
    raw = pd.read_csv(csv_path, dtype=str, keep_default_na=True)
    df = pd.DataFrame()
    df["date"] = raw["date"].fillna("").astype(str).str.strip()
    df["year"] = pd.to_numeric(raw["year"], errors="coerce").fillna(0).astype(int)
    raw_org = raw["organisation"].fillna("Unknown").astype(str).str.strip()
    if "parent_org" in raw.columns:
        parent_raw = raw["parent_org"].fillna("").astype(str).str.strip()
        parent_raw = parent_raw.where(parent_raw != "", raw_org)
    else:
        parent_raw = raw_org
    df["org_code"] = raw_org
    df["parent_org_raw"] = parent_raw
    df["org"] = parent_raw.map(resolve_org)
    df["rocket"] = raw["rocket"].fillna("Unknown").astype(str).str.strip()
    df["site"] = raw["site_name"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    df["country_code"] = raw["country_code"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    df["country"] = df["country_code"].map(resolve_country)
    df["flag_country"] = raw_org.map(resolve_org_flag)
    df["failed"] = pd.to_numeric(raw["failed"], errors="coerce").fillna(0).astype(int)
    df["mission"] = raw["mission"].fillna("").astype(str).str.strip() if "mission" in raw else ""
    df["launch_tag"] = raw["launch_tag"].fillna("").astype(str).str.strip() if "launch_tag" in raw else ""
    if "flight_profile" in raw.columns:
        df["flight_profile"] = raw["flight_profile"].fillna("orbital").astype(str).str.strip().replace("", "orbital")
    else:
        df["flight_profile"] = "orbital"
    df["launch_category"] = [
        _classify_launch_category(t, fp)
        for t, fp in zip(df["launch_tag"], df["flight_profile"])
    ]
    df = df[df["date"] != ""].sort_values("date").reset_index(drop=True)
    return df


def load_kaggle_csv(csv_path: Path) -> pd.DataFrame:
    """Parse either GCAT launches_clean.csv or a generic Kaggle Space Missions CSV."""
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        header = [c.strip().lower() for c in next(csv.reader(fh), [])]

    if {"launch_tag", "organisation", "country_code", "failed"}.issubset(set(header)):
        return load_launches_clean_csv(csv_path)

    rows: list[tuple[str, int, str, str, str, str, int]] = []
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            low = {k.strip().lower(): v for k, v in row.items() if k}
            date = _parse_date(_pick(low, "datum", "date", "launch date"))
            org_raw = _pick(low, "company name", "company", "organisation", "organization", "agency")
            loc = _pick(low, "location", "launch site", "site")
            detail = _pick(low, "detail", "rocket", "vehicle")
            rocket = detail.split("|")[0].strip() if detail else ""
            status = _pick(low, "status mission", "mission status", "status", "outcome")
            if not (date and org_raw and rocket):
                continue
            parts = [p.strip() for p in loc.split(",") if p.strip()]
            country_raw = parts[-1] if len(parts) > 1 else (_pick(low, "country") or "Unknown")
            site = ", ".join(parts[:-1]) if len(parts) > 1 else (loc or "Unknown")
            failed = 0 if status.lower() == "success" else 1
            rows.append((date, int(date[:4]), resolve_org(org_raw), rocket, site or "Unknown", resolve_country(country_raw), failed))

    df = pd.DataFrame(rows, columns=["date", "year", "org", "rocket", "site", "country", "failed"])
    return df.sort_values("date").reset_index(drop=True)


def load_compact_json(json_path: Path) -> pd.DataFrame:
    """Load compact [date, org, rocket, site, country, failed] rows JSON."""
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    rows = [(d, int(d[:4]), o, r, s, c, int(f)) for d, o, r, s, c, f in payload["rows"]]
    df = pd.DataFrame(rows, columns=["date", "year", "org", "rocket", "site", "country", "failed"])
    return df.sort_values("date").reset_index(drop=True)


def resolve_dataset_source() -> tuple[str, Path]:
    """Return (source_kind, path): env CSV -> data/launches_clean.csv -> data/raw/*.csv -> sample.json."""
    if LAUNCH_CSV_PATH:
        explicit = Path(LAUNCH_CSV_PATH)
        if explicit.exists():
            return "gcat_csv", explicit

    if LAUNCHES_CLEAN_PATH.exists():
        return "gcat_csv", LAUNCHES_CLEAN_PATH

    if DATA_RAW_DIR.exists():
        csvs = [p for p in sorted(DATA_RAW_DIR.glob("*.csv")) if p.name != "sites_raw.csv"]
        if csvs:
            return "kaggle_csv", csvs[0]

    if SAMPLE_LAUNCHES_PATH.exists():
        return "sample", SAMPLE_LAUNCHES_PATH

    raise FileNotFoundError("No launch dataset found in data/, data/raw/, or frontend/data/sample/")


@lru_cache(maxsize=1)
def get_dataset() -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load and cache the launch dataset along with metadata about its source."""
    kind, path = resolve_dataset_source()
    df = load_kaggle_csv(path) if kind in {"gcat_csv", "kaggle_csv"} else load_compact_json(path)
    meta = {
        "kind": kind,
        "path": str(path),
        "rows": int(len(df)),
        "year_min": int(df["year"].min()) if len(df) else 0,
        "year_max": int(df["year"].max()) if len(df) else 0,
    }
    return df, meta


@lru_cache(maxsize=1)
def get_non_orbital_dataset() -> pd.DataFrame:
    """Load and cache suborbital/experimental launches from launches_non_orbital.csv."""
    if not LAUNCHES_NON_ORBITAL_PATH.exists():
        return pd.DataFrame()
    return load_launches_clean_csv(LAUNCHES_NON_ORBITAL_PATH)


def reload_dataset() -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clear the cached DataFrame and reload from disk."""
    get_dataset.cache_clear()
    get_non_orbital_dataset.cache_clear()
    return get_dataset()


def filter_launches(
    df: pd.DataFrame,
    y0: int | None = None,
    y1: int | None = None,
    country: str | None = None,
    org: str | None = None,
    outcome: str | None = None,
    category: str | None = None,
    q: str | None = None,
) -> pd.DataFrame:
    """Filter launches by year bounds, country, organisation, outcome, and free-text query."""
    sub = df
    if y0 is not None:
        sub = sub[sub["year"] >= y0]
    if y1 is not None:
        sub = sub[sub["year"] <= y1]
    if country:
        sub = sub[sub["country"] == country]
    if org:
        sub = sub[sub["org"] == org]
    if outcome in {"success", "failure"}:
        want_fail = 1 if outcome == "failure" else 0
        sub = sub[sub["failed"] == want_fail]
    if category and "launch_category" in sub.columns:
        sub = sub[sub["launch_category"] == category]
    if q:
        needle = q.strip().lower()
        if needle:
            mask = (
                sub["org"].str.lower().str.contains(needle, regex=False)
                | sub["rocket"].str.lower().str.contains(needle, regex=False)
                | sub["site"].str.lower().str.contains(needle, regex=False)
            )
            sub = sub[mask]
    return sub


def org_summary_row(name: str, grp: pd.DataFrame) -> dict[str, Any]:
    """Compute grouped launch summary statistics for an organisation."""
    n = int(len(grp))
    rate = float(1.0 - grp["failed"].mean()) if n else 0.0
    return {
        "name": name,
        "country": str(grp["country"].mode().iloc[0]) if n else "Unknown",
        "launches": n,
        "rate": round(rate, 4),
        "first": int(grp["year"].min()) if n else 0,
        "last": int(grp["year"].max()) if n else 0,
        "top_rocket": str(grp["rocket"].value_counts().index[0]) if n else "Unknown",
    }
