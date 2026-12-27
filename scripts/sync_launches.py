import csv, json, urllib.request
from pathlib import Path

CSV_PATH = Path("data/launches_clean.csv")
PENDING_CSV = Path("data/pending_review.csv")
LL2_URL = "https://ll.thespacedevs.com/2.2.0/launch/previous/?lsp__name=SpaceX&limit=10"

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def normalize_text(text: str) -> str:
    """Casefold, strip punctuation, collapse whitespace."""
    if text is None:
        return ""
    cleaned = str(text).strip().casefold()
    # Replace any non‑alphanumeric character with a space
    cleaned = "".join(ch if ch.isalnum() else " " for ch in cleaned)
    # Collapse runs of whitespace and trim.
    cleaned = " ".join(cleaned.split()).strip()
    return cleaned


def normalize_rocket(rocket: str) -> str:
    """Canonical rocket name – strip version suffixes and normalize spacing."""
    if rocket is None:
        return "Falcon 9"
    cleaned = str(rocket).strip().casefold()
    # Remove version suffixes (e.g., "9", "Heavy", "V3") and extra spaces,
    # but keep "falcon 9" as the base name first
    # Replace version tokens after we've captured the base name
    cleaned = cleaned.replace(" heavy", " ").replace(" v", " ").replace(" 3", " ")
    cleaned = " ".join(cleaned.split())
    # If "falcon" is present, normalize to "Falcon 9" or "Falcon Heavy"
    if "falcon" in cleaned:
        if "heavy" in cleaned:
            return "Falcon Heavy"
        # Check for "falcon 9" or "falcon9" patterns
        if "9" in cleaned.split() or cleaned.replace(" ", "").startswith("falcon9"):
            return "Falcon 9"
    # Map to GCAT rocket names
    if "starship" in cleaned:
        return "Starship"
    return "Falcon 9"  # fallback – all Falcon variants map to Falcon 9


def make_dedup_key(date: str, org: str, rocket: str, site: str) -> tuple:
    """Canonical dedup key: (date[:10], norm_org, norm_rocket, norm_canonical_site)."""
    return (date[:10], org, normalize_rocket(rocket), site)


# ---------------------------------------------------------------------------
# Pad mapping – exact GCAT site_name values
# ---------------------------------------------------------------------------
PAD_MAP = {
    "Cape Canaveral Air Station": "Cape Canaveral Air Station, Florida",
    "CCSFS SLC-40": "Cape Canaveral Air Station, Florida",
    "Space Launch Complex 40": "Cape Canaveral Air Station, Florida",
    "SLC-40": "Cape Canaveral Air Station, Florida",
    "South Base": "South Base, Vandenberg Space Force Base, California",
    "Vandenberg SLC-4E": "South Base, Vandenberg Space Force Base, California",
    "Space Launch Complex 4E": "South Base, Vandenberg Space Force Base, California",
    "SLC-4E": "South Base, Vandenberg Space Force Base, California",
    "NASA John F. Kennedy Space Center": "Kennedy Space Center, Florida",
    "Launch Complex 39A": "Kennedy Space Center, Florida",
    "KSC LC-39A": "Kennedy Space Center, Florida",
    "LC-39A": "Kennedy Space Center, Florida",
    "Starbase": "Starbase, Boca Chica Beach, Texas",
    "Orbital Launch Mount A": "Starbase, Boca Chica Beach, Texas",
    "Orbital Launch Pad 2": "Starbase, Boca Chica Beach, Texas",
    "Suborbital Pad A": "Starbase, Boca Chica Beach, Texas",
    "Suborbital Pad B": "Starbase, Boca Chica Beach, Texas",
}


def resolve_pad(raw_pad: str) -> str | None:
    """Return the canonical GCAT site_name or None if unmapped."""
    raw = (raw_pad or "").strip()
    if raw in PAD_MAP:
        return PAD_MAP[raw]
    # Fallback: look for any key that appears as a substring (case‑insensitive)
    lowered = raw.lower()
    for key, clean in PAD_MAP.items():
        if key.lower() in lowered:
            return clean
    return None


# ---------------------------------------------------------------------------
def main() -> None:
    # Load existing rows
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        existing_rows = list(reader)

    # Build dedup set: (date[:10], norm_org, norm_rocket, norm_site)
    existing_keys = set()
    for r in existing_rows:
        d = (r.get("date") or "").strip()
        org = (r.get("organisation") or "").strip()
        rocket = (r.get("rocket") or "").strip()
        site = (r.get("site_name") or "").strip()
        existing_keys.add(make_dedup_key(d, org, rocket, site))

    req = urllib.request.Request(LL2_URL, headers={"User-Agent": "launch-analytics-sync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        items = json.loads(resp.read().decode("utf-8")).get("results", [])

    to_append, quarantined, skipped = [], [], 0
    for item in items:
        name = (item.get("name") or "").strip()
        if "|" in name:
            rocket, tag = [p.strip() for p in name.split("|", 1)]
        else:
            rocket = ((item.get("rocket") or {}).get("configuration", {}).get("name", "Falcon 9"))
            tag = name
        date_str = (item.get("net") or "")[:10]
        if not date_str:
            continue
        if (date_str, tag.lower()) in existing_keys or (date_str, name.lower()) in existing_keys:
            skipped += 1
            continue

        pad_info = item.get("pad") or {}
        raw_pad = f"{pad_info.get('name', '')}, {pad_info.get('location', {}).get('name', '')}".strip(", ")
        clean_pad = resolve_pad(raw_pad)
        if not clean_pad:
            quarantined.append({"date": date_str, "mission": name, "raw_pad": raw_pad, "reason": "UNKNOWN PAD"})
            continue

        # Build canonical values
        norm_org = "SPX"  # SpaceX is the only org we handle in this script; keep existing logic
        norm_rocket = normalize_rocket(rocket)
        norm_site = clean_pad  # already the canonical site_name

        # Deduplication key
        dedup_key = make_dedup_key(date_str, norm_org, norm_rocket, norm_site)
        if dedup_key in existing_keys:
            skipped += 1
            continue

        failed = "1" if "fail" in ((item.get("status") or {}).get("abbrev") or "").lower() else "0"
        row = {col: "" for col in fieldnames}
        row["launch_tag"] = name
        row["date"] = date_str
        row["year"] = date_str[:4]
        row["organisation"] = norm_org
        row["parent_org"] = "SpaceX (USA)"  # kept for compatibility
        row["rocket"] = norm_rocket
        row["mission"] = tag
        row["site_name"] = norm_site
        row["country_code"] = "US"  # derived from pad location (all US for SpaceX)
        # Site code mapping for exact CSV match
        site_code_map = {
            "Cape Canaveral Air Station, Florida": "CC",
            "South Base, Vandenberg Space Force Base, California": "VSFBS",
            "Kennedy Space Center, Florida": "KSC",
            "Starbase, Boca Chica Beach, Texas": "STB",
        }
        site_code = site_code_map.get(norm_site, "")
        if "country_code" in row:
            row["country_code"] = "US"
        if "site_code" in row:
            row["site_code"] = site_code
        row["failed"] = failed

        to_append.append(row)
        existing_keys.add(dedup_key)

    # Append new rows
    if to_append:
        all_rows = existing_rows + to_append
        all_rows.sort(key=lambda r: (r.get("date") or ""))
        with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)

    # Quarantine unknown pads
    if quarantined:
        with PENDING_CSV.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date", "mission", "raw_pad", "reason"])
            w.writeheader()
            w.writerows(quarantined)

    print(f"Sync complete: skipped={skipped}, appended={len(to_append)}, quarantined={len(quarantined)}")


if __name__ == "__main__":
    main()