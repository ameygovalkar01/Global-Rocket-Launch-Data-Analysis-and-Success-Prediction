"""Download GCAT sites.tsv and generate data/gcat_sites.json."""

from __future__ import annotations

import csv
import json
import urllib.request

from backend.config import DATA_DIR

GCAT_SITES_TSV_URL = "https://planet4589.org/space/gcat/tsv/tables/sites.tsv"
OUT_PATH = DATA_DIR / "gcat_sites.json"

LOCAL_SITE_OVERRIDES: dict[str, dict] = {
    "KOD": {"name": "Pacific Spaceport Complex, Kodiak, Alaska", "country": "US"},
    "KSCU": {"name": "Uchinoura Space Center, Kagoshima, Japan", "country": "J"},
    "SHAH": {"name": "Shahroud Missile Test Site, Iran", "country": "IR"},
}


def build_gcat_sites(tsv_text: str) -> dict[str, dict]:
    sites: dict[str, dict] = {}
    reader = csv.DictReader(
        (
            line.removeprefix("#")
            for line in tsv_text.splitlines()
            if line and not line.startswith("# ")
        ),
        delimiter="\t",
    )
    for row in reader:
        code = (row.get("Site") or row.get("Code") or "").strip()
        if not code or code == "-":
            continue
        name = (row.get("Name") or row.get("FullName") or code).strip()
        country = (row.get("StateCode") or row.get("Country") or "").strip()
        if country:
            sites[code] = {"name": name, "country": country}

    if not sites:
        raise RuntimeError("Parsed 0 sites from GCAT sites.tsv — check header format.")

    for code, meta in LOCAL_SITE_OVERRIDES.items():
        sites.setdefault(code, meta)

    return sites


def main() -> None:
    req = urllib.request.Request(
        GCAT_SITES_TSV_URL,
        headers={"User-Agent": "launch-analytics-sync/1.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        tsv_text = resp.read().decode("utf-8", errors="replace")
    sites = build_gcat_sites(tsv_text)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(sites, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Wrote {len(sites)} sites to {OUT_PATH}")


if __name__ == "__main__":
    main()
